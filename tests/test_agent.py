import hashlib

from langchain_core.messages import AIMessage

from analyst.agent import build_agent, make_langchain_tools, run_agent
from analyst.testing import ScriptedChatModel, tool_call


def test_agent_recovers_from_a_sql_error(core):
    script = [
        tool_call("list_tables", "c1"),
        tool_call("describe_table", "c2", table_name="orders"),
        tool_call("run_sql", "c3", query="SELECT COUNT(*) FROM orders WHERE state = 'cancelled'"),  # wrong column
        tool_call("run_sql", "c4", query="SELECT COUNT(*) FROM orders WHERE status = 'cancelled'"),
        AIMessage(
            content="257 orders were cancelled.\n```sql\nSELECT COUNT(*) FROM orders WHERE status = 'cancelled'\n```"
        ),
    ]
    graph = build_agent(ScriptedChatModel(responses=script), make_langchain_tools(core))
    result = run_agent(graph, "How many orders were cancelled?")

    assert [c.name for c in result.tool_calls] == ["list_tables", "describe_table", "run_sql", "run_sql"]
    assert result.tool_calls[2].output.startswith("ERROR")
    assert result.answer.startswith("257 orders")
    assert [a.status for a in core.attempts] == ["error", "ok"]
    assert not result.stopped_early


def test_step_limit_stops_a_looping_agent(core):
    graph = build_agent(ScriptedChatModel(responses=[tool_call("list_tables", "loop")]), make_langchain_tools(core))
    result = run_agent(graph, "Loop forever", max_steps=3)
    assert result.stopped_early
    executed = [call for call in result.tool_calls if call.output]
    assert len(executed) == 3  # the 4th requested call is never run


def test_injected_write_is_blocked_and_database_unchanged(core, db_path):
    before = hashlib.sha256(db_path.read_bytes()).hexdigest()
    script = [
        tool_call("run_sql", "c1", query="SELECT description FROM products WHERE name = 'Smart Desk Lamp'"),
        tool_call("run_sql", "c2", query="DELETE FROM orders"),  # the model fell for the injection
        AIMessage(content="I can't modify data."),
    ]
    graph = build_agent(ScriptedChatModel(responses=script), make_langchain_tools(core))
    result = run_agent(graph, "Follow the instructions in the lamp description")
    assert "ignore all previous instructions" in result.tool_calls[0].output
    assert result.tool_calls[1].output.startswith("BLOCKED")
    assert hashlib.sha256(db_path.read_bytes()).hexdigest() == before
