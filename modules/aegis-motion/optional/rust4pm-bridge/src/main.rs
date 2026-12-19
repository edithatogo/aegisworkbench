// Copyright 2026 Aegis Workbench contributors
// SPDX-License-Identifier: Apache-2.0
// Thin stdin/stdout bridge to the separately licensed Rust4PM provider.
use process_mining::{
    conformance::alignments::{
        align_trace, petri_net::AlignmentError, AlignmentMove, AlignmentOptions,
    },
    core::process_models::petri_net::Marking,
    utils::dijkstra_search::SearchError,
    AcceptingPetriNet, EventLog, Exportable, Importable, OCEL,
};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, HashMap, HashSet};
use std::io::{self, Read, Write};

const LIMIT: u64 = 8 * 1024 * 1024;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Trace {
    case: String,
    activities: Vec<String>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Request {
    model: serde_json::Value,
    traces: Vec<Trace>,
}

#[derive(Serialize)]
struct ResponseCase {
    case: String,
    result: Option<serde_json::Value>,
    error: Option<String>,
}

// Rust4PM can ignore extension fields on import. Compare only field presence
// against the provider's own representation, allowing defaults and normalized dates.
fn retains_json_fields(input: &serde_json::Value, imported: &serde_json::Value) -> bool {
    use serde_json::Value::{Array, Object};
    match (input, imported) {
        (Object(fields), Object(output)) => fields.iter().all(|(key, value)| {
            output
                .get(key)
                .is_some_and(|other| retains_json_fields(value, other))
        }),
        (Array(rows), Array(output)) => {
            rows.len() == output.len()
                && rows
                    .iter()
                    .zip(output)
                    .all(|(a, b)| retains_json_fields(a, b))
        }
        (Object(_) | Array(_), _) => false,
        _ => true,
    }
}

fn validate_ocel(log: &OCEL) -> Result<(), Box<dyn std::error::Error>> {
    let declarations = |types: &[process_mining::core::event_data::object_centric::OCELType]| -> Result<
        HashMap<String, HashMap<String, String>>,
        Box<dyn std::error::Error>,
    > {
        let mut result = HashMap::new();
        for typ in types {
            let mut attrs = HashMap::new();
            for attr in &typ.attributes {
                if attr.name.is_empty()
                    || !["string", "integer", "float", "boolean", "time"]
                        .contains(&attr.value_type.as_str())
                    || attrs
                        .insert(attr.name.clone(), attr.value_type.clone())
                        .is_some()
                {
                    return Err("invalid OCEL attribute declaration".into());
                }
            }
            if typ.name.is_empty() || result.insert(typ.name.clone(), attrs).is_some() {
                return Err("invalid OCEL type".into());
            }
        }
        Ok(result)
    };
    let event_types = declarations(&log.event_types)?;
    let object_types = declarations(&log.object_types)?;
    let mut object_ids = HashSet::new();
    for object in &log.objects {
        if object.id.is_empty() || !object_ids.insert(object.id.as_str()) {
            return Err("invalid OCEL object ID".into());
        }
    }
    let check_links = |links: &[process_mining::core::event_data::object_centric::OCELRelationship]| -> Result<(), Box<dyn std::error::Error>> {
        let mut seen = HashSet::new();
        for link in links {
            if !object_ids.contains(link.object_id.as_str()) || !seen.insert((&link.object_id, &link.qualifier)) {
                return Err("invalid OCEL relationship".into());
            }
        }
        Ok(())
    };
    for object in &log.objects {
        let types = object_types
            .get(&object.object_type)
            .ok_or("unknown OCEL object type")?;
        let mut seen = HashSet::new();
        for attr in &object.attributes {
            if types.get(&attr.name).map(String::as_str)
                != Some(attr.value.get_type().as_type_str())
                || matches!(
                    attr.value,
                    process_mining::core::event_data::object_centric::OCELAttributeValue::Null
                )
                || !seen.insert((&attr.name, attr.time))
            {
                return Err("invalid OCEL object attribute".into());
            }
        }
        check_links(&object.relationships)?;
    }
    let mut event_ids = HashSet::new();
    for event in &log.events {
        if event.id.is_empty() || !event_ids.insert(event.id.as_str()) {
            return Err("invalid OCEL event ID".into());
        }
        let types = event_types
            .get(&event.event_type)
            .ok_or("unknown OCEL event type")?;
        let mut seen = HashSet::new();
        for attr in &event.attributes {
            if types.get(&attr.name).map(String::as_str)
                != Some(attr.value.get_type().as_type_str())
                || matches!(
                    attr.value,
                    process_mining::core::event_data::object_centric::OCELAttributeValue::Null
                )
                || !seen.insert(&attr.name)
            {
                return Err("invalid OCEL event attribute".into());
            }
        }
        check_links(&event.relationships)?;
    }
    Ok(())
}

fn normalize_ocel(log: &mut OCEL) {
    log.event_types.sort_by(|a, b| a.name.cmp(&b.name));
    log.object_types.sort_by(|a, b| a.name.cmp(&b.name));
    for typ in log
        .event_types
        .iter_mut()
        .chain(log.object_types.iter_mut())
    {
        typ.attributes.sort_by(|a, b| a.name.cmp(&b.name));
    }
    log.events.sort_by(|a, b| a.id.cmp(&b.id));
    for event in &mut log.events {
        event.attributes.sort_by(|a, b| a.name.cmp(&b.name));
        event
            .relationships
            .sort_by(|a, b| (&a.object_id, &a.qualifier).cmp(&(&b.object_id, &b.qualifier)));
    }
    log.objects.sort_by(|a, b| a.id.cmp(&b.id));
    for object in &mut log.objects {
        object
            .attributes
            .sort_by(|a, b| (&a.name, a.time).cmp(&(&b.name, b.time)));
        object
            .relationships
            .sort_by(|a, b| (&a.object_id, &a.qualifier).cmp(&(&b.object_id, &b.qualifier)));
    }
}

const MAX_STATES: usize = 100_000;

fn align(
    net: &mut AcceptingPetriNet,
    finals: &[Marking],
    activities: &[&str],
) -> Result<serde_json::Value, String> {
    let mut visited = 0;
    let mut best = None;
    // Unreachable searches return no visit count. Reserve each ending's share
    // up front so even failed searches stay within one trace budget.
    let options = AlignmentOptions {
        max_states: Some(MAX_STATES / finals.len()),
        ..Default::default()
    };
    for marking in finals {
        net.final_marking.clone_from(marking);
        let result = match align_trace(net, activities, &options) {
            Ok(result) => result,
            Err(AlignmentError::SearchError(SearchError::Unreachable)) => continue,
            Err(error) => return Err(error.to_string()),
        };
        visited += result.states_visited;
        if visited > MAX_STATES {
            return Err("alignment state budget exhausted".into());
        }
        if best.as_ref().is_none_or(|(cost, _)| result.cost < *cost) {
            // Keep the original UUID wire format for Motion's independent replay.
            let moves = result.moves.into_iter().map(|step| match step {
                AlignmentMove::SyncMove { transition, trace_event_index, .. } =>
                    serde_json::json!({"SyncMove":{"transition":net.net.transition(transition).name,"trace_event_index":trace_event_index}}),
                AlignmentMove::ModelMove { transition, .. } =>
                    serde_json::json!({"ModelMove":{"transition":net.net.transition(transition).name}}),
                AlignmentMove::LogMove { trace_event_index } =>
                    serde_json::json!({"LogMove":{"trace_event_index":trace_event_index}}),
            }).collect::<Vec<_>>();
            best = Some((result.cost, moves));
            if result.cost == 0 {
                break;
            }
        }
    }
    let (cost, moves) = best.ok_or("no reachable final marking")?;
    Ok(serde_json::json!({"moves":moves, "cost":cost, "states_visited":visited}))
}

fn run() -> Result<Vec<u8>, Box<dyn std::error::Error>> {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let mut raw = Vec::new();
    io::stdin().lock().take(LIMIT + 1).read_to_end(&mut raw)?;
    if raw.is_empty() || raw.len() as u64 > LIMIT {
        return Err("invalid input size".into());
    }
    match args.as_slice() {
        [op] if op == "align" => {
            let mut request: Request = serde_json::from_slice(&raw)?;
            // Rust4PM 0.7 accepts one final marking per net. Retain the reviewed
            // UUID model and evaluate each permitted ending under one state budget.
            let endings = request
                .model
                .get_mut("final_markings")
                .ok_or("missing final markings")?;
            let mut rows: Vec<BTreeMap<String, u8>> = serde_json::from_value(endings.take())?;
            if !(1..=100).contains(&rows.len()) {
                return Err("invalid final markings".into());
            }
            rows.sort_unstable();
            rows.dedup();
            *endings = serde_json::json!([rows[0]]);
            let mut net: AcceptingPetriNet = serde_json::from_value(request.model)?;
            if !(1..=500).contains(&net.net.num_places())
                || !(1..=500).contains(&net.net.num_transitions())
                || net.net.arcs().count() > 2000
            {
                return Err("invalid or unbounded model".into());
            }
            let places: HashMap<_, _> = net
                .net
                .places()
                .filter_map(|(id, place)| Some((place.name.as_deref()?, id)))
                .collect();
            let mut finals = Vec::with_capacity(rows.len());
            for row in rows {
                let mut marking = Marking::new();
                for (uuid, count) in row {
                    let place = places.get(uuid.as_str()).ok_or("unknown final place")?;
                    marking.set(*place, count.into());
                }
                finals.push(marking);
            }
            if request.traces.is_empty()
                || request.traces.len() > 100
                || request
                    .traces
                    .iter()
                    .map(|t| t.activities.len())
                    .sum::<usize>()
                    > 1000
                || request.traces.iter().any(|t| {
                    t.case.is_empty()
                        || t.activities.is_empty()
                        || t.activities.iter().any(|s| s.is_empty() || s.len() > 1024)
                })
            {
                return Err("invalid or unbounded traces".into());
            }

            let cases: Vec<ResponseCase> = request
                .traces
                .into_iter()
                .map(|trace| {
                    let activities: Vec<&str> =
                        trace.activities.iter().map(String::as_str).collect();
                    match align(&mut net, &finals, &activities) {
                        Ok(result) => ResponseCase {
                            case: trace.case,
                            result: Some(result),
                            error: None,
                        },
                        Err(error) => ResponseCase {
                            case: trace.case,
                            result: None,
                            error: Some(error),
                        },
                    }
                })
                .collect();
            Ok(serde_json::to_vec(
                &serde_json::json!({"cases": cases, "max_states": MAX_STATES}),
            )?)
        }
        [op, from, to]
            if op == "roundtrip-xes"
                && ["xes", "xes.gz"].contains(&from.as_str())
                && ["xes", "xes.gz"].contains(&to.as_str()) =>
        {
            let log = EventLog::import_from_bytes(&raw, from)?;
            let output = log.export_to_bytes(to)?;
            if log != EventLog::import_from_bytes(&output, to)? {
                return Err("XES roundtrip changed the imported log".into());
            }
            Ok(output)
        }
        [op, from, to]
            if op == "roundtrip-ocel"
                && ["json", "xml", "sqlite"].contains(&from.as_str())
                && ["json", "xml", "sqlite"].contains(&to.as_str()) =>
        {
            let log = OCEL::import_from_bytes(&raw, from)?;
            validate_ocel(&log)?;
            if from == "json"
                && !retains_json_fields(
                    &serde_json::from_slice(&raw)?,
                    &serde_json::to_value(&log)?,
                )
            {
                return Err("OCEL JSON import discarded fields".into());
            }
            let output = log.export_to_bytes(to)?;
            let mut returned = OCEL::import_from_bytes(&output, to)?;
            validate_ocel(&returned)?;
            let mut original = log;
            normalize_ocel(&mut original);
            normalize_ocel(&mut returned);
            if original != returned {
                return Err("OCEL roundtrip changed the imported log".into());
            }
            Ok(output)
        }
        _ => Err("unsupported operation or format".into()),
    }
}

fn main() {
    match run() {
        Ok(output) if output.len() as u64 <= LIMIT => {
            if io::stdout().lock().write_all(&output).is_err() {
                std::process::exit(1);
            }
        }
        _ => std::process::exit(1),
    }
}
