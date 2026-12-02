"""Private text-only adapter for the pinned official DeepSeek Harness SDK."""
import json
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
import sys

SDK_VERSION = '0.2.2rc2'

# This patch is tied to SDK_VERSION's shipped sdk-minimal bundle. Each model-facing tool is disabled.
PATCH = """
- id: persistent-bash
  disabled: true
- id: persistent-pwsh
  disabled: true
- id: tool-fs
  disabled: true
- id: tool-working-directory
  disabled: true
- id: plugin-package-inventory-deepseek
  disabled: true
- id: session-log-deepseek
  config:
    enabled: false
"""


def available():
    try:
        return version('deepseek-harness-sdk') == SDK_VERSION
    except PackageNotFoundError:
        return False


def run(payload, root, base_url=None):
    from deepseek_harness import DeepSeekHarness

    patch = root / 'text-only.yml'
    patch.write_text(PATCH, encoding='utf-8')
    with DeepSeekHarness(
        provider='deepseek-official', model=payload['model'], profile='sdk-minimal',
        dsh_home=str(root / 'harness'), cwd=str(root), patches=(str(patch),),
        env={'DSH_SYSTEM_PROMPT': payload['system']}, approval_requests=False,
        max_tokens=payload['max_tokens'], base_url=base_url,
    ) as harness:
        result = harness.run(json.dumps(payload['messages'], ensure_ascii=False))
    if result.finish_reason not in (None, 'completed'):
        raise RuntimeError('DeepSeek 未完成回答')
    return result.final_response


if __name__ == '__main__':
    if not available():
        sys.exit(3)
    try:
        answer = run(json.load(sys.stdin), Path.cwd())
        print(json.dumps({'text': answer}, ensure_ascii=False))
    except Exception:
        # Provider exceptions and diagnostics can contain prompts and credentials.
        sys.exit(1)
