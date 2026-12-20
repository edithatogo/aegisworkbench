// Copyright 2026 Aegis Workbench contributors
// SPDX-License-Identifier: Apache-2.0
// Inspect the original XML tokens before accepting the provider's conversion.
// Rust4PM owns all type inference, date parsing and log construction.
use crate::{checked_import, exact_whole_number, EventLog, LIMIT, OCEL};
use process_mining::core::event_data::object_centric::OCELAttributeValue;
use quick_xml::{events::Event, Reader, XmlVersion};
use std::io::Read;

type Error = Box<dyn std::error::Error>;

pub fn check_timestamp(text: &str) -> Result<(), Error> {
    // The provider retains nanoseconds. Additional trailing zeroes are harmless.
    // XES also accepts a colon before the fractional seconds.
    for fraction in text.split(['.', ':']).skip(1) {
        if fraction
            .bytes()
            .take_while(u8::is_ascii_digit)
            .skip(9)
            .any(|c| c != b'0')
        {
            return Err("timestamp precision lost".into());
        }
    }
    Ok(())
}

fn check_float(text: &str, value: f64) -> Result<(), Error> {
    if !value.is_finite() || (value.fract() == 0.0 && !exact_whole_number(text, value)) {
        return Err("lossy XML number".into());
    }
    Ok(())
}

pub fn import_xes(raw: &[u8], format: &str) -> Result<EventLog, Error> {
    let mut plain = Vec::new();
    let bytes = if format == "xes.gz" {
        flate2::read::MultiGzDecoder::new(raw)
            .take(LIMIT + 1)
            .read_to_end(&mut plain)?;
        if plain.len() as u64 > LIMIT {
            return Err("expanded XES too large".into());
        }
        &plain[..]
    } else {
        raw
    };
    check_xml(bytes, None)?;
    Ok(checked_import(bytes, "xes")?)
}

// Accept only fields represented by the provider in this part of the log.
// In particular, an event attribute cannot carry an object change timestamp.
fn fields(
    ocel: bool,
    parent: &str,
    owner: &str,
    name: &str,
) -> Result<&'static [&'static str], Error> {
    Ok(match (ocel, parent, name) {
        (true, "", "log") => &["xmlns"],
        (true, "log", "object-types" | "event-types" | "events" | "objects") => &[],
        (true, "object-types", "object-type") | (true, "event-types", "event-type") => &["name"],
        (true, "object-type" | "event-type" | "object" | "event", "attributes") => &[],
        (true, "object" | "event", "objects") => &[],
        (true, "objects", "object") if owner == "log" => &["id", "type"],
        (true, "events", "event") => &["id", "type", "time"],
        (true, "objects", "relationship") if matches!(owner, "event" | "object") => {
            &["object-id", "qualifier"]
        }
        (true, "attributes", "attribute") => match owner {
            "event" => &["name"],
            "object" => &["name", "time"],
            _ => &["name", "type"],
        },
        (false, "", "log") => &["xes.version", "xes.features", "xmlns"],
        (false, "log", "extension") => &["name", "prefix", "uri"],
        (false, "log", "classifier") => &["name", "keys", "scope"],
        (false, "log", "global") => &["scope"],
        (false, "log", "trace") | (false, "trace", "event") | (false, "list", "values") => &[],
        (false, "extension" | "classifier", _) => return Err("nested XES declaration".into()),
        (false, _, "container" | "list") => &["key"],
        (false, _, "int" | "float" | "boolean" | "id" | "string" | "date") => &["key", "value"],
        _ => return Err("unsupported or misplaced XML element".into()),
    })
}

pub fn check_xml(raw: &[u8], ocel: Option<&OCEL>) -> Result<(), Error> {
    let mut reader = Reader::from_reader(raw);
    reader.config_mut().expand_empty_elements = true;
    let mut events = ocel
        .into_iter()
        .flat_map(|l| &l.events)
        .flat_map(|e| &e.attributes);
    let mut objects = ocel
        .into_iter()
        .flat_map(|l| &l.objects)
        .flat_map(|o| &o.attributes);
    let mut path = Vec::<String>::new();
    let mut declared = 0;
    let mut seen_log = false;
    let mut seen_trace = false;
    loop {
        let tag = match reader.read_event()? {
            Event::Start(tag) => tag,
            Event::End(_) => {
                path.pop().ok_or("unexpected XML end")?;
                continue;
            }
            Event::Comment(_) | Event::Decl(_) => continue,
            Event::Text(t) if t.trim().is_empty() => continue,
            Event::Eof if path.is_empty() && seen_log => break,
            _ => return Err("unsupported XML content".into()),
        };
        let name = tag.name().into_inner();
        if path.is_empty() {
            if name != "log" || seen_log {
                return Err("expected one log".into());
            }
            seen_log = true;
        }
        if path.len() >= 64 {
            return Err("XML nesting too deep".into());
        }
        let mut parents = path.iter().rev().map(String::as_str);
        let parent = parents.next().unwrap_or_default();
        let owner = parents.next().unwrap_or_default();
        // Rust4PM has already returned the log header at the first trace.
        if parent == "log" && ocel.is_none() {
            if seen_trace && name != "trace" {
                return Err("late XES metadata".into());
            }
            seen_trace = name == "trace";
        }
        let allowed = fields(ocel.is_some(), parent, owner, name)?;
        if matches!(name, "event-type" | "object-type") {
            declared += 1;
        }
        let optional = |key: &str| {
            matches!(
                (name, key),
                ("log", _)
                    | ("classifier", "scope")
                    | ("attribute", "type" | "time")
                    | ("relationship", "qualifier")
            )
        };
        let mut missing = allowed.iter().filter(|k| !optional(k)).count();
        for item in tag.attributes() {
            let attr = item?;
            let key = attr.key.into_inner();
            if !allowed.contains(&key) {
                return Err("unsupported XML field".into());
            }
            // Duplicate keys are rejected by quick-xml during iteration.
            if !optional(key) {
                missing -= 1;
            }
            let value = attr.normalized_value(XmlVersion::Implicit1_0)?;
            match (name, key) {
                ("float", "value") => check_float(value.trim(), value.trim().parse()?)?,
                ("date", "value") | (_, "time") => check_timestamp(&value)?,
                ("classifier", "scope") if value != "event" => {
                    return Err("unsupported classifier scope".into())
                }
                ("global", "scope") if !matches!(value.as_ref(), "trace" | "event") => {
                    return Err("unknown global scope".into())
                }
                _ => {}
            }
        }
        if missing > 0 {
            return Err("missing XML field".into());
        }
        if name == "attribute" && matches!(owner, "event" | "object") {
            let value = if owner == "event" {
                events.next().map(|a| &a.value)
            } else {
                objects.next().map(|a| &a.value)
            }
            .ok_or("discarded XML attribute")?;
            let raw = reader.read_text(tag.name())?;
            if raw.contains('<') {
                return Err("nested OCEL value".into());
            }
            let text = quick_xml::escape::unescape(&raw)?;
            match value {
                OCELAttributeValue::Float(n) => check_float(text.trim(), *n)?,
                OCELAttributeValue::Time(_) => check_timestamp(&text)?,
                OCELAttributeValue::String(s) if *s != text => {
                    return Err("changed XML text".into())
                }
                _ => {}
            }
        } else {
            path.push(name.to_owned());
        }
    }
    if ocel.is_some_and(|log| log.event_types.len() + log.object_types.len() != declared) {
        return Err("discarded XML type declaration".into());
    }
    if events.next().is_some() || objects.next().is_some() {
        return Err("unmatched XML attribute".into());
    }
    Ok(())
}
