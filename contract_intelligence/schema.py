"""
Contract Intelligence Schema: 28 Core Fields
Mapped to Senior Manager's 13 Categories and Colleague's Ground Truth.
"""

from dataclasses import dataclass, field
from typing import List, Optional, Any, Dict

# The 28 Core Commercial Fields
TARGET_FIELDS = [
    # 1. Identification & Contract Basics
    {
        "field_id": "contract.umr",
        "category": "Identification",
        "label": "Unique Market Reference (UMR)",
        "gt_field_id": "contract.umr",
        "manager_item": "currency provisions / Identification"
    },
    {
        "field_id": "contract.reinsured",
        "category": "Identification",
        "label": "Reinsured Entities / Cedant",
        "gt_field_id": "contract.reinsured",
        "manager_item": "Identification"
    },
    {
        "field_id": "contract.type",
        "category": "Identification",
        "label": "Contract Type & Basis",
        "gt_field_id": "contract.type",
        "manager_item": "loss-occurrence definitions"
    },
    {
        "field_id": "contract.period",
        "category": "Identification",
        "label": "Period of Cover",
        "gt_field_id": "contract.period",
        "manager_item": "Identification"
    },
    {
        "field_id": "contract.currency",
        "category": "Identification",
        "label": "Contract Currency",
        "gt_field_id": "contract.currency",
        "manager_item": "currency provisions"
    },
    {
        "field_id": "contract.broker",
        "category": "Identification",
        "label": "Placing Broker / Intermediary",
        "gt_field_id": "contract.broker",
        "manager_item": "Identification"
    },

    # 2. Layer 1 Structure & Traps (Endorsement Overrides)
    {
        "field_id": "layer_1.retention",
        "category": "Layer 1 Structure",
        "label": "Layer 1 Retention (Attachment Point)",
        "gt_field_id": "layer_1.retention",
        "manager_item": "attachment",
        "has_override": True
    },
    {
        "field_id": "layer_1.limit",
        "category": "Layer 1 Structure",
        "label": "Layer 1 Limit (100%)",
        "gt_field_id": "layer_1.limit",
        "manager_item": "limits",
        "has_override": True
    },
    {
        "field_id": "layer_1.agreement_limit",
        "category": "Layer 1 Structure",
        "label": "Layer 1 Agreement / Aggregate Limit",
        "gt_field_id": "layer_1.agreement_limit",
        "manager_item": "aggregate limits",
        "has_override": True
    },
    {
        "field_id": "layer_1.reinstatements",
        "category": "Layer 1 Structure",
        "label": "Layer 1 Reinstatements & Rate",
        "gt_field_id": "layer_1.reinstatements",
        "manager_item": "reinstatements"
    },
    {
        "field_id": "deductibles.aad",
        "category": "Layer 1 Structure",
        "label": "Annual Aggregate Deductible (AAD)",
        "gt_field_id": "deductibles.aad",
        "manager_item": "retentions"
    },

    # 3. Layer 2 Structure
    {
        "field_id": "layer_2.retention",
        "category": "Layer 2 Structure",
        "label": "Layer 2 Retention (Attachment Point)",
        "gt_field_id": "layer_2.retention",
        "manager_item": "attachment"
    },
    {
        "field_id": "layer_2.limit",
        "category": "Layer 2 Structure",
        "label": "Layer 2 Limit (100%)",
        "gt_field_id": "layer_2.limit",
        "manager_item": "limits"
    },
    {
        "field_id": "layer_2.reinstatements",
        "category": "Layer 2 Structure",
        "label": "Layer 2 Reinstatements & Rate",
        "gt_field_id": "layer_2.reinstatements",
        "manager_item": "reinstatements"
    },

    # 4. Layer 3 & 4 Structure (Higher Towers & Sublimits)
    {
        "field_id": "layer_3.limit_retention",
        "category": "Higher Layers",
        "label": "Layer 3 Limit xs Retention",
        "gt_field_id": "layer_3.limit",
        "manager_item": "limits"
    },
    {
        "field_id": "layer_4.limit_retention",
        "category": "Higher Layers",
        "label": "Layer 4 Limit xs Retention",
        "gt_field_id": "layer_4.limit",
        "manager_item": "limits"
    },
    {
        "field_id": "limits.gom_windstorm_aggregate",
        "category": "Higher Layers",
        "label": "Gulf of Mexico Named Windstorm Aggregate Cap",
        "gt_field_id": "limits.gom_named_windstorm_annual_aggregate",
        "manager_item": "aggregate limits"
    },

    # 5. Participation & Security Details
    {
        "field_id": "programme.order",
        "category": "Participation & Security",
        "label": "Programme Order % (Cedant Co-participation)",
        "gt_field_id": "programme.order",
        "manager_item": "treaty participation"
    },
    {
        "field_id": "participation.reinsurer_count",
        "category": "Participation & Security",
        "label": "Total Number of Reinsurers",
        "gt_field_id": "participation.reinsurer_count",
        "manager_item": "No of insurers"
    },
    {
        "field_id": "participation.security_change",
        "category": "Participation & Security",
        "label": "Mid-Term Security / Syndicate Replacement",
        "gt_field_id": "participation.security_change",
        "manager_item": "No of insurers",
        "has_override": True
    },

    # 6. Event Definition & Hours Clause
    {
        "field_id": "hours.named_windstorm",
        "category": "Event & Hours Clauses",
        "label": "Named Windstorm Hours Clause (CAT Aggregation)",
        "gt_field_id": "hours.named_windstorm",
        "manager_item": "hours clauses",
        "has_override": True
    },
    {
        "field_id": "hours.earthquake",
        "category": "Event & Hours Clauses",
        "label": "Earthquake / Seaquake Hours Clause",
        "gt_field_id": "hours.earthquake",
        "manager_item": "hours clauses"
    },
    {
        "field_id": "loss_occurrence.definition",
        "category": "Event & Hours Clauses",
        "label": "Loss Occurrence Definition",
        "gt_field_id": "loss_occurrence.definition",
        "manager_item": "loss-occurrence definitions"
    },

    # 7. Financial, Expense & Reinstatement Rules
    {
        "field_id": "reinstatements.premium_basis",
        "category": "Financial & Loss Rules",
        "label": "Reinstatement Premium Calculation Basis",
        "gt_field_id": "reinstatements.calculation_basis",
        "manager_item": "reinstatements"
    },
    {
        "field_id": "expenses.lae_treatment",
        "category": "Financial & Loss Rules",
        "label": "Loss Adjustment Expense (LAE / ALAE) Treatment",
        "gt_field_id": "expenses.lae_treatment",
        "manager_item": "expense treatment"
    },
    {
        "field_id": "claims.cash_loss_threshold",
        "category": "Financial & Loss Rules",
        "label": "Cash Loss Call Threshold",
        "gt_field_id": "claims.cash_loss_limit",
        "manager_item": "expense treatment",
        "has_override": True
    },

    # 8. Inuring Reinsurance & Exclusions (Traps)
    {
        "field_id": "inuring.list",
        "category": "Inuring & Exclusions",
        "label": "Inuring Underlying Reinsurance Protections",
        "gt_field_id": "inuring.list",
        "manager_item": "inuring reinsurance"
    },
    {
        "field_id": "inuring.disregarded",
        "category": "Inuring & Exclusions",
        "label": "Disregarded Reinsurance (Do Not Inure)",
        "gt_field_id": "inuring.disregarded",
        "manager_item": "inuring reinsurance"
    },
    {
        "field_id": "exclusions.cyber_cl380",
        "category": "Inuring & Exclusions",
        "label": "Cyber Exclusion & Write-Back Clauses (CL380)",
        "gt_field_id": "clause.cyber_cl380",
        "manager_item": "exclusions"
    }
]
