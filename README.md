# LLM Resume File Assistant

A small Python project demonstrating LLM function calling with four filesystem tools:
`read_file`, `list_files`, `write_file`, and `search_in_file`.

## Features

- Extracts text and metadata from PDF, DOCX, and TXT files.
- Lists files with optional extension filtering.
- Searches case-insensitively and returns context around each match.
- Writes generated summaries to `outputs/` and creates directories automatically.
- Uses Cohere tool/function calling through Cohere's OpenAI-compatible API to decide which tools to invoke.

## Project structure

```text
llm_resume_file_assistant/
├── fs_tools.py
├── llm_file_assistant.py
├── requirements.txt
├── .env.example
├── README.md
├── sample_data/
│   └── resumes/        # 6 fictional sample resumes (PDF, DOCX, TXT)
└── outputs/            # generated summaries are saved here
```

## Setup

Python 3.10+ is recommended.

```bash
python -m venv .venv
source .venv/bin/activate       # macOS/Linux
# .venv\Scripts\activate        # Windows
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` and set your API key:

```env
COHERE_API_KEY=your_cohere_api_key_here
COHERE_MODEL=command-a-03-2025
```

Keep `.env` private; do not commit API keys.

## Run

Interactive mode:

```bash
python llm_file_assistant.py
```

Single query:

```bash
python llm_file_assistant.py --query "Read all resumes in the resumes folder"
python llm_file_assistant.py --query "Find resumes mentioning Python experience"
python llm_file_assistant.py --query "Create a summary file for resume_john_doe.pdf"
```

If you use a different resume folder, provide its path in the prompt, for example:
`List all PDF resumes in /path/to/resumes`.

The assistant uses the bundled `sample_data/resumes` directory when you refer to
"the resumes folder" without giving a path.

## Use the filesystem tools directly

```python
from fs_tools import read_file, list_files, write_file, search_in_file

print(read_file("sample_data/resumes/resume_john_doe.pdf"))
print(list_files("sample_data/resumes", ".pdf"))
print(search_in_file("sample_data/resumes/resume_john_doe.pdf", "Python"))
print(write_file("outputs/example.txt", "Example output"))
```

## Tool-calling flow

1. The user submits a natural-language request.
2. The assistant sends the request and JSON tool schemas to the Cohere API.
3. The model chooses a tool and supplies structured arguments.
4. Python executes the matching function.
5. The tool result is returned to the model.
6. The model responds, potentially making additional tool calls.

## Notes and limitations

- PDF text extraction works for text-based PDFs. Scanned/image-only PDFs need OCR,
  which is not included in this assignment.
- The file listing is non-recursive.
- The sample candidates and all their contact details are fictional.
- The assistant is instructed not to overwrite source resumes when creating summaries.
- Tool calls operate with the permissions of the local Python process. Only point it
  at directories you trust.

## Demo video (2–3 minutes)

Suggested recording outline:
1. (0:00–0:20) Show the project structure and explain the four tools.
2. (0:20–0:50) Run: `Read all resumes in the resumes folder`.
3. (0:50–1:25) Run: `Find resumes mentioning Python experience`.
4. (1:25–2:05) Run: `Create a summary file for resume_john_doe.pdf`.
5. (2:05–2:30) Open `outputs/` and show the generated summary; briefly explain the
   model → tool schema → Python function → tool result loop.

A live API key and internet connection are required for the LLM demo.


## Cohere API key

Create a Cohere API key at https://dashboard.cohere.com/api-keys and place it
in `.env` as `COHERE_API_KEY`. This project uses Cohere's OpenAI-compatible
endpoint, so the existing JSON function schemas and tool execution loop remain
largely unchanged. See https://docs.cohere.com/docs/compatibility-api.


## Troubleshooting

- Bare filenames such as `resume_john_doe.pdf` are resolved against
  `sample_data/resumes/`.
- Generated summaries are saved in the project's `outputs/` directory.
- Tool-call diagnostics are printed in the terminal with `[llm]` and `[tool]`
  prefixes. If the model answers without invoking tools, the terminal reports
  that no tool calls were returned.
