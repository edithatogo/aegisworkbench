// Copyright 2026 Aegis Workbench contributors
// SPDX-License-Identifier: Apache-2.0
// Thin stdin/stdout bridge to the separately licensed Rust4PM provider.
use process_mining::{
    conformance::alignments::{
        align_trace, petri_net::AlignmentError, AlignmentMove, AlignmentOptions,
    },
    core::process_models::petri_net::Marking,
    utils::dijkstra_search::SearchError,
    AcceptingPetriNet, Control, EventLog, Exportable, Importable, OCEL,
};
use serde::{Deserialize, Serialize};
use serde_json::{value::RawValue, Value};
use std::collections::{BTreeMap, HashMap, HashSet};
use std::io::{self, Read, Write};
use std::sync::atomic::{AtomicBool, Ordering};

mod sqlite;
mod xml;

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

// A warning can mean that the provider skipped a record or replaced a value.
// Cancel the import without exposing the input in diagnostic messages.
fn checked_import<T: Importable>(raw: &[u8], format: &str) -> Result<T, T::Error> {
    let warned = AtomicBool::new(false);
    let control = Control::new()
        .on_warning(|_| warned.store(true, Ordering::Relaxed))
        .cancel_flag(&warned);
    T::import_from_bytes_with(raw, format, Default::default(), &control)
}

// A shortest round-tripping f64 token can name a different decimal integer.
// Keep the float marker and the exact digits for the bridge's next import.
struct OcelJson;

impl serde_json::ser::Formatter for OcelJson {
    fn write_f64<W: ?Sized + Write>(&mut self, writer: &mut W, value: f64) -> io::Result<()> {
        if value.fract() == 0.0 {
            write!(writer, "{value:.1}")
        } else {
            serde_json::ser::CompactFormatter.write_f64(writer, value)
        }
    }
}

// If the imported float is a whole number, compare its exact decimal digits
// with the input. Parsing both sides as f64 would mask rounding and underflow.
fn exact_whole_number(text: &str, value: f64) -> bool {
    let (mantissa, exponent) = text.split_once(['e', 'E']).unwrap_or((text, "0"));
    let (whole, fraction) = mantissa.split_once('.').unwrap_or((mantissa, ""));
    let unsigned = whole.trim_start_matches(['-', '+']);
    let digits = format!("{unsigned}{fraction}");
    let digits = digits.trim_start_matches('0');
    if value == 0.0 {
        return digits.is_empty();
    }
    let expected = format!("{:.0}", value.abs());
    let power = expected.len() as i64 - digits.len() as i64 + fraction.len() as i64;
    text.starts_with('-') == value.is_sign_negative()
        && digits.trim_end_matches('0') == expected.trim_end_matches('0')
        && exponent.parse::<i64>() == Ok(power)
}

// Keep the original tokens until compared with the provider's representation.
// Missing optional collections may default and timestamp spelling may change.
fn check_json_import(input: &RawValue, imported: &Value) -> Result<(), Box<dyn std::error::Error>> {
    let raw = input.get();
    match imported {
        Value::Object(output) => {
            for (key, child) in serde_json::from_str::<BTreeMap<String, &RawValue>>(raw)? {
                check_json_import(child, output.get(&key).ok_or("discarded OCEL field")?)?;
            }
        }
        Value::Array(output) => {
            let rows: Vec<&RawValue> = serde_json::from_str(raw)?;
            if rows.len() != output.len() {
                return Err("OCEL array length changed".into());
            }
            for (row, other) in rows.into_iter().zip(output) {
                check_json_import(row, other)?;
            }
        }
        Value::String(output) if raw.starts_with('"') => {
            let original: String = serde_json::from_str(raw)?;
            if original != *output {
                xml::check_timestamp(&original)?;
            }
        }
        Value::Null => return Err("null or nonfinite OCEL value".into()),
        _ if raw.starts_with(['{', '[']) => return Err("discarded OCEL structure".into()),
        Value::Number(number) if number.is_f64() => {
            let value = number.as_f64().ok_or("invalid OCEL float")?;
            if value.fract() == 0.0 {
                let text: String;
                let literal = if raw.starts_with('"') {
                    text = serde_json::from_str(raw)?;
                    text.as_str()
                } else {
                    raw
                };
                if !exact_whole_number(literal, value) {
                    return Err("lossy OCEL numeric import".into());
                }
            }
        }
        _ => {}
    }
    Ok(())
}

fn import_ocel(raw: &[u8], format: &str) -> Result<OCEL, Box<dyn std::error::Error>> {
    let log = checked_import::<OCEL>(raw, format)?;
    validate_ocel(&log)?;
    match format {
        "json" => check_json_import(serde_json::from_slice(raw)?, &serde_json::to_value(&log)?)?,
        "xml" => xml::check_xml(raw, Some(&log))?,
        "sqlite" => sqlite::check(raw, &log.export_to_bytes("sqlite")?)?,
        _ => {}
    }
    Ok(log)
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
            let log = xml::import_xes(&raw, from)?;
            let output = log.export_to_bytes(to)?;
            if log != xml::import_xes(&output, to)? {
                return Err("XES roundtrip changed the imported log".into());
            }
            Ok(output)
        }
        [op, from, to]
            if op == "roundtrip-ocel"
                && ["json", "xml", "sqlite"].contains(&from.as_str())
                && ["json", "xml", "sqlite"].contains(&to.as_str()) =>
        {
            let log = import_ocel(&raw, from)?;
            let output = if to == "json" {
                let mut bytes = Vec::new();
                log.serialize(&mut serde_json::Serializer::with_formatter(
                    &mut bytes, OcelJson,
                ))?;
                bytes
            } else {
                log.export_to_bytes(to)?
            };
            let mut returned = import_ocel(&output, to)?;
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
