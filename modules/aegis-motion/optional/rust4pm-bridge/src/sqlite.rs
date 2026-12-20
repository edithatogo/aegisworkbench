// Copyright 2026 Aegis Workbench contributors
// SPDX-License-Identifier: Apache-2.0
// Compare the provider's logical tables, not database page layouts or indexes.
// Unknown columns, changed values and duplicate rows must not disappear on import.
use rusqlite::Connection;
use std::collections::BTreeMap;

type Tables = BTreeMap<String, Vec<(String, String)>>;
type Error = Box<dyn std::error::Error>;

fn open(raw: &[u8]) -> Result<(Connection, Tables), Error> {
    let mut db = Connection::open_in_memory()?;
    db.deserialize_read_exact("main", raw, raw.len(), true)?;
    db.execute_batch("PRAGMA temp_store=MEMORY; PRAGMA trusted_schema=OFF; PRAGMA query_only=ON;")?;
    let mut tables = Tables::new();
    {
        let mut query = db.prepare(
            "SELECT m.name, c.name, c.type, c.hidden, m.type
             FROM main.sqlite_schema AS m LEFT JOIN pragma_table_xinfo(m.name) AS c
             WHERE m.type IN ('table','view') AND m.name NOT GLOB 'sqlite_*'
             ORDER BY m.name, c.name",
        )?;
        let mut rows = query.query([])?;
        while let Some(row) = rows.next()? {
            if row.get::<_, i64>(3)? != 0 || row.get::<_, String>(4)? != "table" {
                return Err("unsupported SQLite relation".into());
            }
            tables
                .entry(row.get(0)?)
                .or_default()
                .push((row.get(1)?, row.get(2)?));
        }
    }
    Ok((db, tables))
}

pub fn check(raw: &[u8], exported: &[u8]) -> Result<(), Error> {
    let (before, source) = open(raw)?;
    let (after, returned) = open(exported)?;
    if source != returned {
        return Err("changed SQLite columns".into());
    }
    fn identifier(name: &str) -> String {
        format!("\"{}\"", name.replace('"', "\"\""))
    }
    for (table, columns) in returned {
        let names = columns
            .iter()
            .map(|(name, _)| identifier(name))
            .collect::<Vec<_>>();
        let order = names
            .iter()
            .map(|name| format!("{name} COLLATE BINARY"))
            .collect::<Vec<_>>();
        let sql = format!(
            "SELECT {} FROM main.{} ORDER BY {}",
            names.join(","),
            identifier(&table),
            order.join(",")
        );
        let mut a = before.prepare(&sql)?;
        let mut b = after.prepare(&sql)?;
        let mut left = a.query([])?;
        let mut right = b.query([])?;
        while let Some(row) = left.next()? {
            let other = right.next()?.ok_or("lost SQLite row")?;
            for i in 0..names.len() {
                if row.get_ref(i)? != other.get_ref(i)? {
                    return Err("changed SQLite cell".into());
                }
            }
        }
        if right.next()?.is_some() {
            return Err("unexpected SQLite row".into());
        }
    }
    Ok(())
}
