"use client";
import { useState } from "react";
import { Board, COLUMNS, Member, Task } from "@/lib/api";

const LABEL: Record<string, string> = {
  todo: "To do", in_progress: "In progress", blocked: "Blocked", review: "Review", done: "Done",
};
const PRIO: Record<number, string> = {
  1: "bg-red-100 text-red-700", 2: "bg-amber-100 text-amber-700",
  3: "bg-sky-100 text-sky-700", 4: "bg-slate-100 text-slate-600",
};

type Props = {
  board: Board;
  members: Member[];
  canEdit: boolean;
  onMove: (taskId: number, status: string) => Promise<void>;
};

export default function KanbanBoard({ board, members, canEdit, onMove }: Props) {
  const [dragging, setDragging] = useState<Task | null>(null);
  const [over, setOver] = useState<string | null>(null);
  const name = (id: number | null) => members.find((m) => m.id === id)?.email.split("@")[0] ?? null;

  return (
    <div className="grid grid-cols-1 md:grid-cols-5 gap-3">
      {COLUMNS.map((col) => (
        <div key={col}
          onDragOver={(e) => { e.preventDefault(); setOver(col); }}
          onDragLeave={() => setOver(null)}
          onDrop={async () => {
            setOver(null);
            if (dragging && dragging.status !== col) await onMove(dragging.id, col);
            setDragging(null);
          }}
          className={`rounded-lg p-2 min-h-[200px] ${over === col ? "bg-indigo-100" : "bg-slate-200/60"}`}>
          <h3 className="text-xs font-semibold uppercase text-slate-600 mb-2 flex justify-between">
            {LABEL[col]} <span>{board[col]?.length ?? 0}</span>
          </h3>
          <div className="space-y-2">
            {(board[col] ?? []).map((t) => (
              <div key={t.id} draggable={canEdit}
                onDragStart={() => setDragging(t)}
                className="bg-white rounded shadow-sm p-2 text-sm cursor-grab">
                <p className="font-medium">{t.title}</p>
                <div className="flex justify-between mt-2 text-xs">
                  <span className={`px-1.5 py-0.5 rounded ${PRIO[t.priority]}`}>P{t.priority}</span>
                  <span className="text-slate-500">{name(t.assignee_id) ?? "unassigned"}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
