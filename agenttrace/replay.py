import uuid
from datetime import datetime, timezone
from agenttrace.store import (
    copy_steps_for_fork, create_fork_record, get_run,
)


async def fork_run(
    db,
    source_run_id: str,
    fork_from_step: int,
    modified_messages: list,
) -> str:
    """
    Create a new run forked from source_run_id at fork_from_step.
    Steps 0..fork_from_step-1 are copied with status='replayed'.
    Returns new_run_id. Live execution starts at fork_from_step externally.
    """
    new_run_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()

    source = await get_run(db, source_run_id)
    fork_name = f"Fork of '{source['name']}' at step {fork_from_step}"

    await db.execute(
        """INSERT INTO runs
           (id, name, status, source_fork_id, fork_step_index, started_at)
           VALUES (?, ?, 'running', ?, ?, ?)""",
        (new_run_id, fork_name, source_run_id, fork_from_step, now),
    )
    await db.commit()

    await copy_steps_for_fork(db, source_run_id, new_run_id, fork_from_step)

    await create_fork_record(
        db,
        source_run_id=source_run_id,
        fork_step_index=fork_from_step,
        new_run_id=new_run_id,
        modified_prompt={"messages": modified_messages},
    )

    return new_run_id
