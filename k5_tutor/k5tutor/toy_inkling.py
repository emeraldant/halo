"""A stand-in tokenizer with Inkling 2's turn layout, for CPU tests. No real tokenizer file is needed.

The markers and the layout of a turn are those of thinkingmachines/Inkling-2-Mini: its chat template and the
`response_template` in its tokenizer_config.json, read on Dec 3, 2026. The template below is a short rewrite
that renders the same layout for system, user and assistant turns, reasoning, the reasoning level, and a tool
declaration. The vocabulary is single bytes.
"""

from __future__ import annotations

MARKERS = ["<|endoftext|>", "<|message_user|>", "<|message_model|>", "<|message_system|>", "<|content_text|>",
           "<|content_model_end_sampling|>", "<|content_thinking|>", "<|end_message|>", "<|content_xml|>",
           "<|content_invoke_tool_json|>"]

CHAT_TEMPLATE = (
    "{%- set role_token = {'user': '<|message_user|>', 'assistant': '<|message_model|>', 'system': '<|message_system|>'} -%}"
    "{%- set levels = {'none': 0, 'minimal': 0.1, 'low': 0.2, 'medium': 0.7, 'high': 0.9} -%}"
    "{%- if tools -%}<|message_system|>tool_declare<|content_xml|>{{ tools | tojson }}<|end_message|>{%- endif -%}"
    "{%- set state = namespace(effort=false) -%}"
    "{%- for m in messages -%}"
    "{%- if not state.effort and m.role != 'system' -%}<|message_system|><|content_text|>Thinking effort level: "
    "{{ levels[reasoning_effort] if reasoning_effort is defined and reasoning_effort is not none else 0.9 }}<|end_message|>"
    "{%- set state.effort = true -%}{%- endif -%}"
    "{%- if m.role == 'assistant' and m.reasoning_content -%}<|message_model|><|content_thinking|>{{ m.reasoning_content }}<|end_message|>{%- endif -%}"
    "{{ role_token[m.role] }}<|content_text|>{{ m.content }}<|end_message|>"
    "{%- if m.role == 'assistant' -%}<|content_model_end_sampling|>{%- endif -%}"
    "{%- endfor -%}")

RESPONSE_TEMPLATE = {
    "defaults": {"role": "assistant"},
    "start_anchor_pattern": r"<\|end_message\|>|<\|content_model_end_sampling\|>",
    "fields": {
        "reasoning_content": {"open_pattern": r"(?:<\|message_model\|>[^<]*)?<\|content_thinking\|>", "close": "<|end_message|>",
                              "repeats": True, "join": "", "content": "text", "content_args": {"strip": False}},
        "content": {"open_pattern": r"(?:<\|message_model\|>[^<]*)?<\|content_text\|>", "close": "<|end_message|>",
                    "repeats": True, "join": "", "content": "text", "content_args": {"strip": False}},
        "tool_calls": {"open_pattern": r"(?:<\|message_model\|>[^<]*)?<\|content_invoke_tool_json\|>", "close": "<|end_message|>",
                       "repeats": True, "content": "json",
                       "transform": {"type": "function", "function": {"name": "{content.name}", "arguments": "{content.args}"}}}}}


def inkling_like_tokenizer(with_response_template: bool = True):
    import transformers
    from tokenizers import AddedToken, Tokenizer, decoders, models, pre_tokenizers

    alphabet = sorted(pre_tokenizers.ByteLevel.alphabet())
    tok = Tokenizer(models.BPE(vocab={ch: i for i, ch in enumerate(alphabet)}, merges=[]))
    tok.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
    tok.decoder = decoders.ByteLevel()
    tok.add_special_tokens([AddedToken(m, special=True) for m in MARKERS])
    fast = transformers.PreTrainedTokenizerFast(tokenizer_object=tok, pad_token="<|endoftext|>", eos_token="<|content_model_end_sampling|>")
    fast.chat_template = CHAT_TEMPLATE
    if with_response_template:
        fast.response_template = RESPONSE_TEMPLATE
    return fast
