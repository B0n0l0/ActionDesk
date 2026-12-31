# ActionDesk

ActionDesk is a small local AI-assisted task organiser. Paste messy notes, review extracted actions and priorities, and save only the tasks you accept. Every suggestion has a source excerpt; the app keeps the original deadline separate from any planning date.

## How it works

- Open tasks are sorted high, normal, then low priority; within a priority, the earliest due or planned date comes first. Undated high-priority work stays above dated normal and low work.
- A local language model proposes actions, owners, explicit dates and priorities. Editable review protects against omissions, false actions and incorrect priorities.
- For missing deadlines, the user can suggest the next unoccupied day, accept it, change it or clear it. This is optional planning, not a fabricated source deadline. The suggestion starts tomorrow and skips dates occupied by open saved and selected draft tasks; it does not know about calendars, public holidays or dependencies.
- SQLite stores the reviewed tasks and evidence snippets, not every original note. Duplicate title/evidence pairs are ignored, and tasks can be completed or reopened.

## Run locally

1. Install Python 3.10+ and [Ollama](https://ollama.com/). Start Ollama; run `ollama pull qwen2.5:3b` once to download the default model. The default Ollama model is supported by the adapter but was **not** independently qualified.
2. From this project directory, run `python app.py` (or `python3 app.py`) and open http://127.0.0.1:8765.
3. Paste a fictional note from [samples](samples/). Select **Analyse with local AI**, compare the suggestions with the note, and correct or reject them. Highlight missing action text and select **Add highlighted text as task**. Use **Suggest next free day** for an undated task if you want to schedule it. Select and save only the reviewed actions.
4. Try completing and reopening a saved task. Restart the app to check that tasks persist. Stop with Ctrl+C.

No Python dependencies, API key or paid inference service are required. All runtime traffic goes to the local application and local inference server. The app is a single-user proof of concept and is not suitable for an internet-facing deployment. Do not publish a live SQLite database or use private notes in a public demo.

### Reproduce the tested local model

The live synthetic evaluation used the official [llama.cpp b6763](https://github.com/ggml-org/llama.cpp/releases/tag/b6763) Linux x64 CPU runtime and the publisher's [Qwen2.5 1.5B Instruct Q4_K_M GGUF](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/blob/main/qwen2.5-1.5b-instruct-q4_k_m.gguf). Verify downloads against:

- Runtime ZIP/archive SHA-256: `14ade22286e00d58918a4bfc1d281cb09ad60112c100ab2e6085cfdfd867abbe`
- Model SHA-256: `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`

From the extracted Linux runtime directory:

```sh
LD_LIBRARY_PATH="$PWD/build/bin" ./build/bin/llama-server -m /path/to/model.gguf --host 127.0.0.1 --port 18080 -c 2048 -t 4 --alias actiondesk-local
```

Then start the app from this project directory:

```sh
ACTIONDESK_BACKEND=llama.cpp python3 app.py
```

The server has a finite context window; longer notes may need a larger context or model.

## Tests and AI transparency

```sh
python -m unittest -v
node test_ui.js
```

Eleven Python tests and eight JavaScript scenarios passed. Python integration uses real HTTP and temporary SQLite with an explicitly mocked model; the JS test runs actual page logic against lightweight DOM/fetch doubles. Separate assistant-operated real browser and local-model runs are described in [VALIDATION.md](VALIDATION.md), with their limitations and sample results.

This project was designed interactively and implemented using an OpenAI assistant. The project owner proposed the next available day for undated work, approved the distinction between source deadlines and planned dates, requested priority-first sorting after reviewing the UI, and requested AI-suggested priorities. These are the owner's design choices. The assistant wrote and tested the implementation and operated the recorded runs. No independent owner-operated test, sole authorship or professional development experience is being claimed.

## Known limitations and next steps

Evidence matching is not semantic proof: an extracted action may already be completed or cancelled, an owner may be omitted, or priority may be wrong. The live model missed the plumber task and suggested five non-actions across the first five samples with the new prompt. Review is essential. Improve semantic action filtering and compare prompts on new held-out synthetic notes before making accuracy claims.
