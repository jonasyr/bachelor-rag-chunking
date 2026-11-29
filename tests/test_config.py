import config


def test_explore_constants():
    # ADR 0052: the curves contain the confirmatory k, the stress test only other k
    assert config.EXPLORE_KS[3] == config.TOP_K == 5
    assert set(config.STRESS_TOP_KS).isdisjoint({config.TOP_K})
    assert config.STRESS_WEAK_MODEL != config.LLM_MODEL
    assert config.STRESS_WEAK_MODEL_FALLBACK not in (config.STRESS_WEAK_MODEL, config.LLM_MODEL)
    assert config.EXPLORE_OUTPUT_DIR.name == "explore"
    assert config.EXPLORE_OUTPUT_DIR.parent == config.OUTPUT_DIR
    assert config.EXPLORE_DIR.name == "explore"
    # exploratory outputs never land in the confirmatory folders
    assert config.EXPLORE_OUTPUT_DIR not in (config.TABLES_DIR, config.FIGURES_DIR)


def test_explore_ragas_scope():
    # answer metrics in every condition, context metrics once per new k (ADR 0052)
    answer = set(config.STRESS_RAGAS_ANSWER_METRICS)
    context = set(config.STRESS_RAGAS_CONTEXT_METRICS)
    assert answer.isdisjoint(context)
    assert answer | context == set(config.RAGAS_METRICS)


def test_stress_drop_order_keeps_the_core_comparisons():
    # ADR 0052: dropped first when the budget is short; luna-k1 (k effect of the answer model),
    # mini-k5 (weak model at the main k, with K0) and the re-rated k = TOP_K cells stay
    order = config.STRESS_DROP_ORDER
    assert order == ("mini-k3", "luna-k3", "mini-k1")
    assert len(set(order)) == len(order)
    kept = {"luna-k1", f"mini-k{config.TOP_K}", f"luna-k{config.TOP_K}"}
    kept.add(config.STRESS_MAIN_K5_CONDITION)
    assert kept.isdisjoint(order)
