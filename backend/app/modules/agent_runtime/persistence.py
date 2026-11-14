"""
ULTRON Stage 7.1: Persistent Checkpoint & Idempotency Storage
Provides SQLite disk-backed checkpoint persistence for LangGraph missions,
ensuring complete crash recovery across backend restarts without duplicate work.
"""

import os
import json
import sqlite3
import hashlib
import asyncio
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple
from datetime import datetime

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.sqlite import SqliteSaver


class OperationState(str, Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMMITTED = "COMMITTED"
    FAILED = "FAILED"
    UNKNOWN = "UNKNOWN"
    RECONCILIATION_REQUIRED = "RECONCILIATION_REQUIRED"


class ReconciliationResult(tuple):
    """
    Dual-type result representing an operation reconciliation outcome.
    Can be unpacked directly as a 2-tuple (is_committed, cached_result) for backward compatibility,
    and also provides full attribute access (.state, .result, .notes, .is_committed).
    """
    def __new__(cls, state: OperationState, result: Optional[Any], notes: str):
        is_committed = (state == OperationState.COMMITTED)
        obj = super().__new__(cls, (is_committed, result))
        obj.state = state
        obj.is_committed = is_committed
        obj.result = result
        obj.notes = notes
        return obj

    def to_tuple_3(self) -> Tuple[OperationState, Optional[Any], str]:
        return (self.state, self.result, self.notes)


class DualSqliteSaver(SqliteSaver):
    """
    Enhanced SqliteSaver that supports both synchronous invoke() and asynchronous ainvoke()
    by delegating async methods to the worker threadpool.
    """

    async def aget_tuple(self, config):
        return await asyncio.to_thread(self.get_tuple, config)

    async def alist(self, config, *, filter=None, before=None, limit=None):
        def _list():
            return list(self.list(config, filter=filter, before=before, limit=limit))
        items = await asyncio.to_thread(_list)
        for item in items:
            yield item

    async def aput(self, config, checkpoint, metadata, new_versions):
        return await asyncio.to_thread(self.put, config, checkpoint, metadata, new_versions)

    async def aput_writes(self, config, writes, task_id):
        return await asyncio.to_thread(self.put_writes, config, writes, task_id)


DEFAULT_CHECKPOINT_DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))),
    "storage",
    "ultron_graph_checkpoints.sqlite",
)


def get_sqlite_checkpoint_conn(db_path: Optional[str] = None) -> sqlite3.Connection:
    """Creates or returns an active SQLite connection configured for checkpointing."""
    target_path = db_path or DEFAULT_CHECKPOINT_DB_PATH
    os.makedirs(os.path.dirname(target_path), exist_ok=True)
    conn = sqlite3.connect(target_path, check_same_thread=False, timeout=10.0)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    return conn


def get_persistent_checkpointer(db_path: Optional[str] = None) -> BaseCheckpointSaver:
    """Returns a disk-persisted DualSqliteSaver instance for LangGraph supporting sync and async."""
    conn = get_sqlite_checkpoint_conn(db_path)
    saver = DualSqliteSaver(conn)
    # Ensure tables are set up
    saver.setup()
    return saver


def backup_checkpoints(backup_path: Optional[str] = None, source_path: Optional[str] = None) -> str:
    """Creates a consistent hot online backup of the SQLite checkpoint database."""
    src = source_path or DEFAULT_CHECKPOINT_DB_PATH
    dst = backup_path or f"{src}.backup_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with sqlite3.connect(src) as src_conn:
        with sqlite3.connect(dst) as dst_conn:
            src_conn.backup(dst_conn)
    return dst


class IdempotencyManager:
    """
    Manages deduplication and safe reconciliation for non-repeatable operations
    (payments, publishing, external messages, webhooks, destructive operations).
    Enforces deterministic state transitions and prevents blind retries of uncertain operations.
    """

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or DEFAULT_CHECKPOINT_DB_PATH
        self._external_verifiers: Dict[str, Callable[[Dict[str, Any]], Tuple[OperationState, Optional[Any], str]]] = {}
        self._init_db()

    def _init_db(self):
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS ultron_idempotent_operations (
                    idempotency_key TEXT PRIMARY KEY,
                    mission_id TEXT,
                    task_id TEXT,
                    operation_type TEXT,
                    tool_id TEXT,
                    parameters_hash TEXT,
                    status TEXT, -- PENDING, IN_PROGRESS, COMMITTED, FAILED, UNKNOWN, RECONCILIATION_REQUIRED
                    external_tx_id TEXT,
                    result_json TEXT,
                    reconciliation_notes TEXT,
                    created_at TEXT,
                    updated_at TEXT,
                    verified_at TEXT
                );
            """)
            # Migration safety check for columns in existing databases
            cursor = conn.cursor()
            cursor.execute("PRAGMA table_info(ultron_idempotent_operations)")
            cols = [c[1] for c in cursor.fetchall()]
            for col, col_type in [
                ("external_tx_id", "TEXT"),
                ("reconciliation_notes", "TEXT"),
                ("verified_at", "TEXT"),
            ]:
                if col not in cols:
                    try:
                        conn.execute(f"ALTER TABLE ultron_idempotent_operations ADD COLUMN {col} {col_type};")
                    except Exception:
                        pass

            conn.execute("""
                CREATE TABLE IF NOT EXISTS ultron_mission_checkpoints (
                    mission_id TEXT PRIMARY KEY,
                    task_id TEXT,
                    thread_id TEXT,
                    checkpoint_id TEXT,
                    state_json TEXT,
                    completed_specialists_json TEXT,
                    pending_specialists_json TEXT,
                    recovery_history_json TEXT,
                    status TEXT,
                    updated_at TEXT
                );
            """)

    def register_external_verifier(
        self,
        operation_type: str,
        verifier_fn: Callable[[Dict[str, Any]], Tuple[OperationState, Optional[Any], str]],
    ) -> None:
        """Registers a service-specific verifier for querying external systems."""
        self._external_verifiers[operation_type.upper()] = verifier_fn

    @staticmethod
    def generate_key(mission_id: str, task_id: str, tool_id: str, parameters: Dict[str, Any]) -> str:
        param_repr = json.dumps(parameters, sort_keys=True)
        raw = f"{mission_id}:{task_id}:{tool_id}:{param_repr}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def get_operation(self, idempotency_key: str) -> Optional[Dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT idempotency_key, mission_id, task_id, operation_type, tool_id,
                       status, external_tx_id, result_json, reconciliation_notes, created_at, updated_at, verified_at
                FROM ultron_idempotent_operations WHERE idempotency_key = ?
            """, (idempotency_key,))
            row = cursor.fetchone()
            if not row:
                return None
            return {
                "idempotency_key": row[0],
                "mission_id": row[1],
                "task_id": row[2],
                "operation_type": row[3],
                "tool_id": row[4],
                "status": row[5],
                "external_tx_id": row[6],
                "result": json.loads(row[7]) if row[7] else None,
                "reconciliation_notes": row[8],
                "created_at": row[9],
                "updated_at": row[10],
                "verified_at": row[11],
            }

    def record_operation_start(
        self,
        idempotency_key: str,
        mission_id: str,
        task_id: str,
        operation_type: str,
        tool_id: str,
        parameters: Dict[str, Any],
        external_tx_id: Optional[str] = None,
    ) -> None:
        """Records initial PENDING state before dispatch."""
        now = datetime.utcnow().isoformat()
        param_hash = hashlib.sha256(json.dumps(parameters, sort_keys=True).encode("utf-8")).hexdigest()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT OR REPLACE INTO ultron_idempotent_operations 
                (idempotency_key, mission_id, task_id, operation_type, tool_id, parameters_hash, status, external_tx_id, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (idempotency_key, mission_id, task_id, operation_type.upper(), tool_id, param_hash, OperationState.PENDING.value, external_tx_id, now, now))

    def record_operation_in_progress(
        self,
        idempotency_key: str,
        mission_id: str,
        task_id: str,
        operation_type: str,
        tool_id: str,
        parameters: Dict[str, Any],
        external_tx_id: Optional[str] = None,
    ) -> None:
        """Transitions operation to IN_PROGRESS right before external transmission."""
        now = datetime.utcnow().isoformat()
        param_hash = hashlib.sha256(json.dumps(parameters, sort_keys=True).encode("utf-8")).hexdigest()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT OR REPLACE INTO ultron_idempotent_operations 
                (idempotency_key, mission_id, task_id, operation_type, tool_id, parameters_hash, status, external_tx_id, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (idempotency_key, mission_id, task_id, operation_type.upper(), tool_id, param_hash, OperationState.IN_PROGRESS.value, external_tx_id, now, now))

    def record_operation_committed(
        self,
        idempotency_key: str,
        result: Any,
        external_tx_id: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> None:
        """Transitions operation to COMMITTED once definitive success is established."""
        now = datetime.utcnow().isoformat()
        res_json = json.dumps(result) if result is not None else None
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                UPDATE ultron_idempotent_operations
                SET status = ?, result_json = ?, external_tx_id = COALESCE(?, external_tx_id),
                    reconciliation_notes = ?, updated_at = ?, verified_at = ?
                WHERE idempotency_key = ?
            """, (OperationState.COMMITTED.value, res_json, external_tx_id, notes, now, now, idempotency_key))

    def record_operation_failed(
        self,
        idempotency_key: str,
        error_message: str,
        external_tx_id: Optional[str] = None,
    ) -> None:
        """Transitions operation to FAILED when receiving service definitively reports rejection."""
        now = datetime.utcnow().isoformat()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                UPDATE ultron_idempotent_operations
                SET status = ?, external_tx_id = COALESCE(?, external_tx_id),
                    reconciliation_notes = ?, updated_at = ?
                WHERE idempotency_key = ?
            """, (OperationState.FAILED.value, external_tx_id, error_message, now, idempotency_key))

    def record_reconciliation_required(
        self,
        idempotency_key: str,
        reason: str,
        external_tx_id: Optional[str] = None,
    ) -> None:
        """Marks operation as requiring human intervention (Section 20 gate)."""
        now = datetime.utcnow().isoformat()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                UPDATE ultron_idempotent_operations
                SET status = ?, external_tx_id = COALESCE(?, external_tx_id),
                    reconciliation_notes = ?, updated_at = ?
                WHERE idempotency_key = ?
            """, (OperationState.RECONCILIATION_REQUIRED.value, external_tx_id, reason, now, idempotency_key))

    def reconcile_operation_status(
        self,
        idempotency_key: str,
        external_verifier: Optional[Callable[[Dict[str, Any]], Tuple[OperationState, Optional[Any], str]]] = None,
    ) -> Tuple[OperationState, Optional[Dict[str, Any]], str]:
        """
        Reconciles operation status after crash/interruption using local records and external evidence.
        Strict invariant:
        - COMMITTED -> returns cached result, prevents re-execution.
        - FAILED -> reports failure, safe to retry with new idempotency key.
        - IN_PROGRESS / UNKNOWN:
          Queries receiving service when verifier is available.
          If outcome cannot be established safely, transitions to RECONCILIATION_REQUIRED.
          NEVER blindly repeats!
        """
        op = self.get_operation(idempotency_key)
        if not op:
            return ReconciliationResult(OperationState.UNKNOWN, None, "Operation key not found in ledger.")

        current_status = op["status"]

        # 1. If already COMMITTED, return cached deliverable
        if current_status == OperationState.COMMITTED.value:
            return ReconciliationResult(OperationState.COMMITTED, op["result"], "Operation already committed and verified.")

        # 2. If already marked FAILED, return failure status
        if current_status == OperationState.FAILED.value:
            return ReconciliationResult(OperationState.FAILED, None, f"Operation failed previously: {op.get('reconciliation_notes', '')}")

        # 3. If already marked RECONCILIATION_REQUIRED, human intervention is mandatory
        if current_status == OperationState.RECONCILIATION_REQUIRED.value:
            return ReconciliationResult(
                OperationState.RECONCILIATION_REQUIRED,
                None,
                f"Section 20 human approval required: {op.get('reconciliation_notes', 'Uncertain external status')}",
            )

        # 4. If IN_PROGRESS or PENDING, attempt external evidence verification
        verifier = external_verifier or self._external_verifiers.get(op.get("operation_type", "").upper())
        if verifier is not None:
            try:
                verdict, ext_result, notes = verifier(op)
                if verdict == OperationState.COMMITTED:
                    self.record_operation_committed(idempotency_key, ext_result, notes=notes)
                    return ReconciliationResult(OperationState.COMMITTED, ext_result, f"Verified COMMITTED from external service: {notes}")
                elif verdict == OperationState.FAILED:
                    self.record_operation_failed(idempotency_key, notes)
                    return ReconciliationResult(OperationState.FAILED, None, f"Verified FAILED from external service: {notes}")
                else:
                    reason = f"EXTERNAL_STATUS_UNCERTAIN: Receiving service returned '{verdict}'. {notes}"
                    self.record_reconciliation_required(idempotency_key, reason)
                    return ReconciliationResult(OperationState.RECONCILIATION_REQUIRED, None, reason)
            except Exception as e:
                reason = f"EXTERNAL_VERIFICATION_ERROR: Exception while querying external service: {e}"
                self.record_reconciliation_required(idempotency_key, reason)
                return ReconciliationResult(OperationState.RECONCILIATION_REQUIRED, None, reason)

        # 5. No verifier available to prove receiving service state
        reason = (
            f"OPERATION_IN_PROGRESS_POST_CRASH: Operation '{op['tool_id']}' ({op['operation_type']}) "
            f"was left IN_PROGRESS. No external service evidence available. "
            f"Blind repeat forbidden to prevent duplicate external actions. Section 20 human intervention required."
        )
        self.record_reconciliation_required(idempotency_key, reason)
        return ReconciliationResult(OperationState.RECONCILIATION_REQUIRED, None, reason)

    def reconcile_external_operation(
        self,
        idempotency_key: str,
        external_verifier: Optional[Callable[[Dict[str, Any]], Tuple[OperationState, Optional[Any], str]]] = None,
    ) -> Tuple[OperationState, Optional[Dict[str, Any]], str]:
        """Explicit 3-tuple return for external operation reconciliation."""
        res = self.reconcile_operation_status(idempotency_key, external_verifier=external_verifier)
        return (res.state, res.result, res.notes)

    def save_mission_checkpoint(
        self,
        mission_id: str,
        task_id: str,
        thread_id: str,
        checkpoint_id: str,
        state: Dict[str, Any],
        completed_specialists: List[str],
        pending_specialists: List[str],
        recovery_entry: Optional[str] = None,
    ) -> None:
        now = datetime.utcnow().isoformat()
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT recovery_history_json FROM ultron_mission_checkpoints WHERE mission_id = ?", (mission_id,))
            row = cursor.fetchone()
            history = json.loads(row[0]) if (row and row[0]) else []
            if recovery_entry:
                history.append({"entry": recovery_entry, "timestamp": now})

            conn.execute("""
                INSERT OR REPLACE INTO ultron_mission_checkpoints
                (mission_id, task_id, thread_id, checkpoint_id, state_json, completed_specialists_json, pending_specialists_json, recovery_history_json, status, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                mission_id,
                task_id,
                thread_id,
                checkpoint_id,
                json.dumps(state),
                json.dumps(completed_specialists),
                json.dumps(pending_specialists),
                json.dumps(history),
                state.get("mission_status", "ACTIVE"),
                now
            ))

    def load_mission_checkpoint(self, mission_id: str) -> Optional[Dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT mission_id, task_id, thread_id, checkpoint_id, state_json, completed_specialists_json, pending_specialists_json, recovery_history_json, status, updated_at
                FROM ultron_mission_checkpoints WHERE mission_id = ?
            """, (mission_id,))
            row = cursor.fetchone()
            if not row:
                return None
            return {
                "mission_id": row[0],
                "task_id": row[1],
                "thread_id": row[2],
                "checkpoint_id": row[3],
                "state": json.loads(row[4]) if row[4] else {},
                "completed_specialists": json.loads(row[5]) if row[5] else [],
                "pending_specialists": json.loads(row[6]) if row[6] else [],
                "recovery_history": json.loads(row[7]) if row[7] else [],
                "status": row[8],
                "updated_at": row[9],
            }


global_idempotency_manager = IdempotencyManager()
