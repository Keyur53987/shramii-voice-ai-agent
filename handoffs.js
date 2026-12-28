db.call_records.find(
  {"handoff.priority": {$in: ["urgent", "normal"]}},
  {_id: 1, visit_id: 1, action: 1, handoff: 1}
).sort({"service_date": -1, "_id": 1});
