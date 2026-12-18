"""감사 기록. 반드시 업무 쓰기와 같은 트랜잭션 안에서 부른다. 명세 §12."""

from sqlalchemy import text


def write_audit(
    db,
    *,
    actor_user_id: int | None,
    actor_role: str,
    action_type: str,
    target_table: str | None,
    target_id: int | None,
    summary: str = "",
) -> None:
    db.execute(
        text(
            """
            INSERT INTO audit_logs (actor_user_id, actor_role, action_type, target_table, target_id, summary)
            VALUES (:actor_user_id, :actor_role, :action_type, :target_table, :target_id, :summary)
            """
        ),
        {
            "actor_user_id": actor_user_id,
            "actor_role": actor_role,
            "action_type": action_type,
            "target_table": target_table,
            "target_id": target_id,
            "summary": summary,
        },
    )
