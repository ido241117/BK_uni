"""Test stub of instances.policy.fee_tiers: (lo, hi, base, rate, over) per term type."""
BIG = 99

def fee_tiers(tuition, program):
    out = {}
    for rule in tuition["tuition_rules"]:
        if program not in rule["programs"] and "*" not in rule["programs"]:
            continue
        fm = rule["fee_model"]
        for typ in rule["semester_types"]:
            tiers = out.setdefault(typ, [])
            if fm["type"] == "per_credit":
                tiers.append((1, BIG, 0, fm["rate_per_credit"], 0))
                continue
            for t in fm["tiers"]:
                lo = t["condition"]["min_credits"]; hi = t["condition"].get("max_credits", BIG)
                if t["fee_type"] == "flat":
                    tiers.append((lo, hi, round(t["flat_fee"] * (1 - t["discount"]), 6), 0, hi))
                else:
                    tiers.append((lo, hi, t["base_fee"], t["rate_per_credit"], t["excess_over"]))
    return out
