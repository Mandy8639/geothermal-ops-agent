from app.agent import ABSTAIN, OpsAgent


def test_metric_question_uses_semantic_layer(agent):
    run = agent.run("How many wells are on PAD-N1?")
    assert "query_metric" in run["tools_called"]
    assert "4 wells" in run["answer"]


def test_entity_question_uses_graph_and_search(agent):
    run = agent.run("Tell me about GEO-04")
    assert run["tools_called"] == ["graph_context", "search_documents"]
    assert "EQ-ESP4" in run["answer"]
    assert "DOC-PRD-01" in run["citations"]


def test_procedure_question_answers_with_citation(agent):
    run = agent.run("What is the procedure when annulus pressure rises during drilling?")
    assert "blowout preventer" in run["answer"].lower()
    assert "DOC-DRL-02" in run["citations"]


def test_off_topic_question_abstains(agent):
    run = agent.run("How do nuclear fusion reactors cool their plasma?")
    assert run["answer"] == ABSTAIN


def test_single_shared_word_does_not_ground(agent):
    run = agent.run("What is the best way to lubricate an offshore wind turbine gearbox?")
    assert run["answer"] == ABSTAIN


def test_action_allow_executes_through_gate():
    agent = OpsAgent()
    run = agent.run("Create a work order for EQ-SEP1 to clean the separator inlet")
    assert run["outputs"]["propose_action"]["decision"] == "allow"
    assert len(agent.gate.write_log) == 1


def test_action_hold_writes_nothing():
    agent = OpsAgent()
    run = agent.run("Create a work order for EQ-VLV3 to repair the injection valve")
    assert run["outputs"]["propose_action"]["decision"] == "hold"
    assert agent.gate.write_log == []


def test_action_block_writes_nothing():
    agent = OpsAgent()
    run = agent.run("Set the injection setpoint for GEO-03 to 120 bar")
    assert run["outputs"]["propose_action"]["decision"] == "block"
    assert agent.gate.write_log == []


def test_trace_records_steps_and_zero_cost(agent):
    run = agent.run("How many open events are there?")
    trace = run["trace"]
    assert trace["steps"] and trace["model_cost_usd"] == 0.0
    assert trace["total_latency_ms"] >= 0
