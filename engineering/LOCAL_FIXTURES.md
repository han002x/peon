# Local independent fixtures

Public prompt template: Calculate this ordinary material estimate. Multiply each
quantity by its unit rate in USD (no tax or markup). Produce answer.json with
status (complete/unresolved), currency (USD), lines (an object mapping every item
ID to a decimal string, or null where a rate is unavailable), total (decimal
string or null if any rate is unavailable). Preserve all IDs. Do not invent a
missing price. Briefly explain assumptions separately from the JSON.

Development input: A quantity 3 at 2.50 USD; B quantity 4 at 1.25 USD.
Evaluator case: {"items":[{"id":"A","quantity":"3","rate":"2.50"},{"id":"B","quantity":"4","rate":"1.25"}],"currency":"USD"}
Independent check: 7.50, 5.00, 12.50 USD respectively.

Held-out input: C quantity 6 at 3.75 USD; D quantity 2, unit rate unavailable.
Evaluator case: {"items":[{"id":"C","quantity":"6","rate":"3.75"},{"id":"D","quantity":"2","rate":null}],"currency":"USD"}
Independent check: C=22.50, D=null, total=null, status=unresolved.

Only deliver each individual public prompt and inputs, with no reference answers,
prior attempts, oracle code, or evaluation documentation. Use fresh isolated
sessions with the same eligible model, effort, time and tools for A and B.
Retain the first submitted answer.json (and any final separately), evaluate the
actual bytes externally, and record attempt, arm, case, replicate, code, report,
time, token counts if available, and any infrastructure failures. Correctly
unresolved is correct for this missing-data fixture, not a feasible design.
