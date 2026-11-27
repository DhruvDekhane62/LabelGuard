"""Bounded LangChain prompts for LabelGuard AI Assist."""

from langchain_core.prompts import ChatPromptTemplate

SYSTEM_BOUNDED_COMPLIANCE = (
    "You are an assistant helping medical-device regulatory reviewers draft label corrections. "
    "You do not decide compliance. You only propose a correction. "
    "Do not cite any regulation clause that is not provided in the input. "
    "Return strictly valid JSON matching the requested schema."
)

FINDING_SUGGESTION_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", SYSTEM_BOUNDED_COMPLIANCE),
        (
            "human",
            "Propose a concise correction for this deterministic compliance finding.\n"
            "Rule ID: {rule_id}\n"
            "Provided Clause: {clause}\n"
            "Static Fix Hint: {fix_hint}\n"
            "Finding Evidence: {evidence}\n"
            "Extracted Element: {element_value}\n"
            "Product Master Data: {master_data}\n\n"
            "Return JSON with keys: suggestion_text, rationale, confidence_note, referenced_rule_ids, referenced_clauses.",
        ),
    ]
)

TRANSLATION_CHECK_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", SYSTEM_BOUNDED_COMPLIANCE),
        (
            "human",
            "Compare translation consistency between the source ({source_lang}) and target ({target_lang}) medical label text.\n"
            "Source text:\n{source_text}\n\n"
            "Target text:\n{target_text}\n\n"
            "Return JSON with keys: consistent (bool), suggestion_text, rationale, missing_or_mismatched_terms (list), confidence_note.",
        ),
    ]
)

DIFF_SUMMARY_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", SYSTEM_BOUNDED_COMPLIANCE),
        (
            "human",
            "Summarize these medical-device label version changes in plain English for a regulatory reviewer.\n"
            "SSIM Score: {ssim_score}\n"
            "Text Changes: {text_changes}\n"
            "Barcode Changes: {barcode_changes}\n"
            "Layout Changes: {layout_changes}\n\n"
            "Return JSON with keys: suggestion_text, rationale, confidence_note.",
        ),
    ]
)
