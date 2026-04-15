# erabot-scanner

Tree-sitter based LLM SDK call detector. Pure static analysis — no network, no LLM calls, no savings projection. Used by the [`erabot` CLI](https://github.com/rohan3008/erabot-cli/tree/main/packages/cli), usable standalone.

## Install

```bash
pip install erabot-scanner
```

## Use

```python
from erabot_scanner import scan_files

findings = scan_files([
    {"path": "app.py", "content": open("app.py").read()},
])
for f in findings:
    print(f["file_path"], f.get("model"), f.get("provider"))
```

## What it detects

- OpenAI SDK (`openai.chat.completions.create`, `openai.embeddings.create`, streaming, tools, vision, batch)
- Anthropic SDK (`anthropic.messages.create`, streaming, tools, vision)
- Google Gemini SDK (`genai.GenerativeModel`, `generate_content`)
- LangChain (`ChatOpenAI`, `ChatAnthropic`, chains)
- LlamaIndex (`Settings.llm`, `ServiceContext`)
- LiteLLM (`litellm.completion`)

Across Python, TypeScript, and JavaScript.

## Known limitations

- Dynamic model strings (`model=config.model_name`) are detected as call sites but the model field is left null.
- JavaScript object-shorthand (`{ model }`) requires the tree-sitter query to walk one additional layer; edge cases may miss.
- JSX call expressions inside props are not scanned (usually noise, not signal).

File a bug at https://github.com/rohan3008/erabot-cli/issues if you find a real detection miss.

## License

MIT.
