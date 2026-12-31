# Validation and observed AI mistakes

All six notes in `samples/` are fictional. The assistant, not the project owner, operated the recorded runs. The local model and inference runtime are not bundled.

## Reproducible automated checks

`python -m unittest -v`: 11/11 tests passed; localhost HTTP integration uses a mocked extraction response and temporary SQLite. Tests cover explicit calendar dates and date-token boundaries, additive legacy migration, selected task save, duplicate protection, priority-first order, undated planning, stable ties, completion and reopening. `node test_ui.js`: 8/8 scenarios passed using the actual page script with DOM/fetch doubles.

## Local model evaluation

The same Qwen2.5 1.5B Instruct Q4_K_M model and llama.cpp b6763 CPU runtime used all six notes at temperature zero, context 2048 and four threads, through the application's actual HTTP extraction route. Six HTTP 200 responses; no mocks. This is a small synthetic evaluation, not a benchmark of general accuracy.

| Sample group | Expected actions detected | Correct accepted proposals | Correct priorities on true actions |
|---|---:|---:|---:|
| First five notes, previous prompt | 8/10 | 8/9 | 8/8 |
| First five notes, priority prompt | 9/10 | 9/14 | 7/9 |
| New priority note, priority prompt | 5/5 | 5/5 | 5/5 |
| Six notes, priority prompt | 14/15 | 14/19 | 12/14 |

The revised prompt recovered one previously missed action but produced five extra proposed actions: completed insurance renewal, already-discussed storeroom, cancelled carpet removal, paid locksmith, and completed/cancelled printer work. It also labelled the projector and latch work high without adequate evidence and omitted Sam's stated owner. The plumber was still missed because its returned evidence did not match the source. The new priority fixture got all five expected actions and priorities; the model returned an unsupported `urgent` label for the customer incident, and the explicit urgent-language guard elevated that task to high. The app leaves results editable and requires review before saving.

### Samples and expected actions

| File | Genuine actions expected |
|---|---|
| 01-event.txt | Mina sends venue checklist by 2027-01-05; Jay tests projector (no date). |
| 02-home.txt | Book plumber when quotes arrive (no owner/date); Sam submits urgent meter reading by 2027-01-03. |
| 03-study.txt | Zola shares exercises by 2027-01-07; review examples before next call (no owner/date). |
| 04-facility-holdout.txt | Lebo replaces latch by 2027-04-05; confirm delivery door width (no owner/date). |
| 05-archive-holdout.txt | Nandi uploads inventory by 2027-05-20; identify missing labels (no owner/date). |
| 06-priority.txt | Restore critical backup (high, undated); send status update (normal, due 2027-01-05); organise archive labels (low); review urgent customer incident (high); file non-urgent invoice (low). |

## Real browser observations and corrections

A separate real Chrome headless 145.0.7632.77 run against the older live 1.5B prompt saved two selected tasks from sample 01. The model missed the plumber and owner Sam in sample 02; the assistant added the missing source-highlighted action, corrected the owner and saved both, then verified the shared task list and completion filter. This was manual review, not an automatic model repair.

One observed AI-written code defect: a date substring validator allowed 2027-01-05 to match reference code 2027-01-051. A targeted test reproduced the defect; token-boundary validation and a regression now reject it. A separate browser save bug queried all inputs rather than selection checkboxes. The actual page script reproduced one-of-two tasks being saved. Narrowing the selector to checkbox inputs corrected it and the true browser run later confirmed both selected tasks saved.

The planning-date browser test used a fictional explicit January 1 date and offered January 2 and 3 for undated tasks. One plan was confirmed; the other cleared. No task persisted before reviewed save, explicit due dates remained unchanged and the restart matched all three saved records.

The priority-first browser test used five synthetic tasks: three high (including one undated), one normal, one low. All high rows appeared before normal/low. The undated high row remained genuinely undated and displayed a warning. Completion/reopen and restart matched all five stored records. This was a manual browser test without model inference, separate from the live AI priority fixture.

These checks demonstrate scoped behavior, not production readiness, default-model performance, or the project owner's personal execution.
