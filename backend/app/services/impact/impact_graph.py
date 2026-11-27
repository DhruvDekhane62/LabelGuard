"""Change-impact dependency graph (Product -> Label -> Market -> Language) using NetworkX."""

from __future__ import annotations

from typing import Any

import networkx as nx

FIELD_REF_ALIASES: dict[str, set[str]] = {
    "manufacturer_address": {"manufacturer_address", "manufacturer"},
    "manufacturer": {"manufacturer", "manufacturer_address"},
    "udi_di": {"udi_di", "barcode_udi"},
    "shelf_life_months": {"shelf_life_months", "expiry_date"},
    "sterile": {"sterile", "sterilization_method", "symbol_sterile"},
    "sterilization_method": {"sterilization_method", "sterile"},
    "single_use": {"single_use", "warnings", "symbol_single_use"},
    "model_no": {"model_no"},
    "rx_only": {"rx_only", "warnings"},
    "ce_notified_body": {"ce_notified_body", "ce_mark"},
    "authorized_rep": {"authorized_rep"},
    "symbol_edition": {"symbol_edition"},
}


def build_impact_graph_and_affected(
    product: dict[str, Any],
    labels: list[dict[str, Any]],
    changed_field: str,
) -> dict[str, Any]:
    """Build a NetworkX DiGraph (Product -> Label -> Market -> Language) and compute affected versions."""
    g = nx.DiGraph()
    p_node = f"product:{product['id']}"
    g.add_node(
        p_node,
        kind="product",
        label=product["name"],
        subtitle=f"{product['model_no']} · {product['udi_di']}",
    )

    aliases = FIELD_REF_ALIASES.get(changed_field, {changed_field})
    affected: list[dict[str, Any]] = []

    for lbl in labels:
        l_node = f"label:{lbl['id']}"
        m_node = f"market:{lbl['market_code']}"
        lang_node = f"lang:{lbl['market_code']}:{lbl['language_code']}"

        g.add_node(l_node, kind="label", label=lbl["label_type"], subtitle=f"{lbl['market_code']}/{lbl['language_code']}")
        g.add_node(m_node, kind="market", label=lbl["market_code"], subtitle=lbl["market_name"])
        g.add_node(lang_node, kind="language", label=lbl["language_code"].upper(), subtitle=lbl["language_name"])

        g.add_edge(p_node, l_node, relation="HAS_LABEL")
        g.add_edge(l_node, m_node, relation="TARGETS_MARKET")
        g.add_edge(m_node, lang_node, relation="IN_LANGUAGE")

        for ver in lbl.get("versions", []):
            matching_elements = [
                el
                for el in ver.get("elements", [])
                if (el.get("source_field_ref") in aliases) or (el.get("field_name") in aliases)
            ]
            # Also match market-specific rules (e.g. rx_only -> US, authorized_rep/ce_notified_body -> EU)
            market_reason = None
            if changed_field == "rx_only" and lbl["market_code"] == "US":
                market_reason = "US prescription labeling (Rx only) applies to US market"
            elif changed_field in {"authorized_rep", "ce_notified_body"} and lbl["market_code"] == "EU":
                market_reason = f"EU MDR field '{changed_field}' applies to EU market"

            if matching_elements or market_reason or changed_field in {"udi_di", "manufacturer", "manufacturer_address", "shelf_life_months", "sterile", "single_use"}:
                reason = (
                    f"References {', '.join(sorted({el.get('field_name') or el.get('source_field_ref') for el in matching_elements}))}"
                    if matching_elements
                    else (market_reason or f"Product master field '{changed_field}' is printed/checked on {lbl['label_type']} ({lbl['market_code']})")
                )
                affected.append(
                    {
                        "label_id": str(lbl["id"]),
                        "label_version_id": str(ver["id"]),
                        "version_no": ver["version_no"],
                        "state": ver["state"],
                        "label_type": lbl["label_type"],
                        "market_code": lbl["market_code"],
                        "market_name": lbl["market_name"],
                        "language_code": lbl["language_code"],
                        "language_name": lbl["language_name"],
                        "reason": reason,
                        "matching_elements": [
                            {"field_name": el.get("field_name"), "source_field_ref": el.get("source_field_ref")}
                            for el in matching_elements
                        ],
                    }
                )

    nodes = [{"id": n, **attrs} for n, attrs in g.nodes(data=True)]
    edges = [{"source": u, "target": v, **attrs} for u, v, attrs in g.edges(data=True)]
    return {"affected": affected, "graph": {"nodes": nodes, "edges": edges}}
