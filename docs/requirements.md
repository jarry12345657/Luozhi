# typeless-lite Requirements

## Goal

typeless-lite is a lightweight voice input tool for Chinese speech-driven programming and daily writing. The first product goal is reliable capture, ASR, correction, formatting, and paste-to-cursor with practical configuration hooks for personal vocabulary and workflow-specific output.

## Initial Scope

The following eight feature directions are feasible. The first version implements them with configuration files, hotkeys, and CLI diagnostics rather than a full settings UI.

| Feature | Initial implementation | Status |
| --- | --- | --- |
| Mode switching | `REFINE_MODE` and `--mode` support `auto`, `plain`, `chat`, `formal`, `email`, `notes`, `code`, `translate_en` | Implemented |
| Personal vocabulary | `REFINE_GLOSSARY` and `REFINE_GLOSSARY_FILE` support terms and `wrong=right` mappings | Implemented |
| Voice snippets | `SNIPPETS` and `SNIPPETS_FILE` expand trigger phrases to reusable text | Implemented |
| Edit selected text | `HOTKEY_EDIT_SELECTION` records an edit instruction for current selected text | Implemented |
| Programming dictation | `code` mode and base prompt convert spoken code intent into structured code/text | Implemented |
| History and retry | `history.jsonl`, `--history`, `--retry-last`, and `--diagnostics-last` | Implemented |
| App profiles | `APP_PROFILE_RULES` maps active window title fragments to refine modes | Implemented |
| Diagnostics | Saved audio diagnostics plus structured history timings and RMS | Implemented |

## Non-Goals For This Version

- No full graphical settings editor.
- No packaged FunASR executable by default; FunASR remains a high-accuracy source-mode option because of size and memory cost.
- No cloud ASR integration beyond OpenAI-compatible transcription support already present.

## Functional Requirements

- Press `F8` to start/stop dictation and paste the corrected result to the active cursor.
- Press `F7` to edit selected text: select text, press `F7`, speak the edit instruction, press `F7` again to apply.
- Press `F9` to exit.
- Save diagnostics when `SAVE_AUDIO=1`.
- Save text history when `SAVE_HISTORY=1`.
- Allow direct wav testing through `--transcribe-file`.
- Never require committing `.env` or user API keys.

## Quality Requirements

- All prompt/config parsing logic must have unit tests.
- Startup and import self-tests must pass before release.
- At least one real wav regression check should be run before packaging.
- Generated packages must include `.env.example` but not repository-private secrets.

