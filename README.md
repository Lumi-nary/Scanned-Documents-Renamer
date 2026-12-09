# Scanned Documents Renamer

A Windows app that watches your scanner's output folder, reads new PDFs, and renames and files them by client. It starts with built-in offline OCR. You can also connect a local or cloud vision model.

## Get started

1. Download the Windows installer or portable ZIP from the [latest release](https://github.com/Lumi-nary/Scanned-Documents-Renamer/releases/latest).
2. In **Folders & Settings**, choose the **Scanner Output Folder** and **Clients Root Folder**, then select **Save Settings**.
3. Select **Start Ingestion** and drop a test PDF into the scanner output folder. Check its filename and destination in the **Live Ingestion Feed**.

For a batch from one client, select and lock that client under **Active Client Context**. Clear the selection before scanning a mixed batch.

## Add a document rule

1. Open **Instructions → Add Document Type**. Give the rule a name and add distinctive phrases from the document heading.
2. Enter a filename pattern such as `Lease Agreement MM_DD_YYYY.pdf`. Lower priority numbers are checked first.
3. Select **Apply to draft**, review it with **Preview processing prompt**, then select **Save instructions**. Test with a copy of a scan.

Select **Draft a rule with AI** to copy a prompt into your AI assistant. Fill in the brief with redacted examples, then paste the results into the rule editor. Built-in OCR supports fixed filenames and the `MM_DD_YYYY` date placeholder. AI providers can follow field extraction instructions and fill placeholders such as `<Lease_No>`.

## Choose a processing model

Open **Folders & Settings → Document processing**. Use **Built-in OCR** to keep processing offline. A vision model can help when scans contain handwriting, faint stamps, or complex layouts. Cloud providers receive page images and extracted text.

| Provider | Suggested model | Use |
| --- | --- | --- |
| OpenRouter | `google/gemini-3.5-flash-lite` | Routine scans. Try `google/gemini-3.8-flash` for dense layouts. |
| OpenAI | `gpt-6-luna` | Routine extraction. Try `gpt-6.1-terra` for harder layouts. |
| DeepSeek | `deepseek-flash` | Image input through the direct DeepSeek API. |
| Groq | `qwen/qwen3.8-27b` | Up to three images per request. |
| Ollama | `gemma4:e4b` | Local vision. Install it with `ollama pull gemma4:e4b`. |

For **LM Studio** or a **Custom endpoint**, enter the model ID from your server. For a custom endpoint, also enter the API base URL.

## Run from source

From the repository folder, install the dependencies and launch the desktop app.

```sh
python -m pip install -r requirements.txt
python app.py
```

Use `python main.py --help` for command-line options. See [settings.example.json](settings.example.json) and [.env.example](.env.example) for configuration examples.

Run the tests with `python -m unittest discover`.

## License

[PolyForm Noncommercial License 1.0.0](LICENSE).

Required Notice: Copyright (c) 2026 Lumi-nary (<https://github.com/Lumi-nary>)
