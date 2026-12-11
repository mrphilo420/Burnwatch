"""Screening service: one entry point for paste, upload, CLI, and benchmark."""

from __future__ import annotations

from typing import Any

import conformal as C


def verdict_for(res: dict[str, Any]) -> dict[str, Any]:
    if res.get("unprocessable"):
        return {
            "label": "Unprocessable: needs human review",
            "level": "referral",
            "note": "The document failed the validity gate before scoring, so no "
                    "conformal evidence exists. Neither an alert nor an acquittal: "
                    "refer it to human review. Scoring proceeds only for documents "
                    "that pass the gate, at the full level-α budget.",
        }
    if res["alert"]:
        return {
            "label": "Alert: flag for review",
            "level": "alert",
            "note": "The document departed from the human reference distribution at the requested false-alert level. This flags the document for review; it does not by itself establish AI authorship or misconduct.",
        }
    return {
        "label": "No alert: insufficient evidence",
        "level": "clear",
        "note": "No executed action crossed its conformal boundary. The document retains an insufficient-evidence status; non-rejection does not certify human authorship.",
    }


def screen_document(text: str, bundle, alpha: float, construction: str = "both",
                    pre=None, n_tokens=None) -> dict[str, Any]:
    """Run one or more constructions and attach verdicts.

    This is the only place the three paths are dispatched. The web layer,
    upload path, and future CLI should call this function.
    """
    if construction == "both":
        ra = C.screen_a(text, bundle, alpha, pre=pre, n_tokens=n_tokens, sparse=C.USE_SPARSE_A)
        ra["verdict"] = verdict_for(ra)
        rs = C.screen_simes(text, bundle, alpha, pre=pre, n_tokens=n_tokens)
        rs["verdict"] = verdict_for(rs)
        rb = C.screen_b(text, bundle, alpha, pre=pre, n_tokens=n_tokens)
        rb["verdict"] = verdict_for(rb)
        return {"construction": "both", "alpha": alpha, "m": bundle.m,
                "A": ra, "S": rs, "B": rb, "text": text}
    if construction == "A":
        res = C.screen_a(text, bundle, alpha, pre=pre, n_tokens=n_tokens, sparse=C.USE_SPARSE_A)
    elif construction == "A_sparse":
        res = C.screen_a(text, bundle, alpha, pre=pre, n_tokens=n_tokens,
                         weights=C.SPARSE_A_WEIGHTS)
    elif construction == "A_sparse2":
        res = C.screen_a(text, bundle, alpha, pre=pre, n_tokens=n_tokens,
                         weights=C.SPARSE_A2_WEIGHTS)
    elif construction == "B_full":
        res = C.screen_b_full(text, bundle, alpha, pre=pre, n_tokens=n_tokens)
    elif construction == "Simes":
        res = C.screen_simes(text, bundle, alpha, pre=pre, n_tokens=n_tokens)
    elif construction == "Mondrian":
        res = C.screen_b(text, bundle, alpha, pre=pre, n_tokens=n_tokens, mondrian=True)
    else:
        res = C.screen_b(text, bundle, alpha, pre=pre, n_tokens=n_tokens)
    res["verdict"] = verdict_for(res)
    return res
