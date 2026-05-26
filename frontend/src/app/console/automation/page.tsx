"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Copy, Plus } from "lucide-react";
import { PageHeader } from "@/components/layout/app-shell";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

type BotReply = { id: string; name: string | null; trigger_keyword: string | null; reply_type: string | null; status: number; data: { body?: string } };
type BotFlow = { id: string; name: string; start_trigger_subject: string | null; status: number; data: Record<string, unknown> };

export default function AutomationPage() {
  const qc = useQueryClient();
  const [reply, setReply] = useState({ name: "", trigger_keyword: "", body: "" });
  const [flowName, setFlowName] = useState("");
  const replies = useQuery({ queryKey: ["bot-replies"], queryFn: () => api.get<BotReply[]>("/api/v1/bots/replies") });
  const flows = useQuery({ queryKey: ["bot-flows"], queryFn: () => api.get<BotFlow[]>("/api/v1/bots/flows") });
  const createReply = useMutation({
    mutationFn: () => api.post("/api/v1/bots/replies", { name: reply.name, trigger_keyword: reply.trigger_keyword, reply_type: "text", data: { body: reply.body } }),
    onSuccess: () => {
      setReply({ name: "", trigger_keyword: "", body: "" });
      qc.invalidateQueries({ queryKey: ["bot-replies"] });
    },
  });
  const duplicate = useMutation({ mutationFn: (id: string) => api.post(`/api/v1/bots/replies/${id}/duplicate`), onSuccess: () => qc.invalidateQueries({ queryKey: ["bot-replies"] }) });
  const createFlow = useMutation({
    mutationFn: () => api.post("/api/v1/bots/flows", { name: flowName, data: { nodes: [], edges: [] } }),
    onSuccess: () => {
      setFlowName("");
      qc.invalidateQueries({ queryKey: ["bot-flows"] });
    },
  });

  return (
    <>
      <PageHeader title="Automation" description="Bot replies and bot-flow data foundation. Visual canvas wiring remains a later polish task." />
      <div className="grid gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader><div><CardTitle>Bot replies</CardTitle><CardDescription>Simple text reply automation with duplicate support.</CardDescription></div></CardHeader>
          <form className="mb-5 grid gap-2 md:grid-cols-4" onSubmit={(e) => { e.preventDefault(); createReply.mutate(); }}>
            <Input placeholder="Name" value={reply.name} onChange={(e) => setReply({ ...reply, name: e.target.value })} />
            <Input placeholder="Trigger" value={reply.trigger_keyword} onChange={(e) => setReply({ ...reply, trigger_keyword: e.target.value })} />
            <Input className="md:col-span-2" placeholder="Reply text" value={reply.body} onChange={(e) => setReply({ ...reply, body: e.target.value })} />
            <Button type="submit"><Plus className="h-4 w-4" />Add Reply</Button>
          </form>
          <div className="space-y-2">
            {replies.data?.map((item) => (
              <div key={item.id} className="flex items-center justify-between rounded-lg border border-zinc-200 p-3 text-sm dark:border-zinc-800">
                <div><div className="font-medium">{item.name}</div><div className="text-xs text-zinc-500">{item.trigger_keyword} {"->"} {item.data?.body}</div></div>
                <Button size="sm" variant="outline" onClick={() => duplicate.mutate(item.id)}><Copy className="h-4 w-4" />Duplicate</Button>
              </div>
            ))}
          </div>
        </Card>
        <Card>
          <CardHeader><div><CardTitle>Bot flows</CardTitle><CardDescription>Stores flow builder nodes and edges as JSONB.</CardDescription></div></CardHeader>
          <form className="mb-5 flex gap-2" onSubmit={(e) => { e.preventDefault(); createFlow.mutate(); }}>
            <Input placeholder="Flow name" value={flowName} onChange={(e) => setFlowName(e.target.value)} />
            <Button type="submit"><Plus className="h-4 w-4" />Add Flow</Button>
          </form>
          <div className="space-y-2">
            {flows.data?.map((item) => (
              <div key={item.id} className="rounded-lg border border-zinc-200 p-3 text-sm dark:border-zinc-800">
                <div className="font-medium">{item.name}</div>
                <div className="text-xs text-zinc-500">{JSON.stringify(item.data)}</div>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </>
  );
}
