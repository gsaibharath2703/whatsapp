const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export type VendorEvent =
  | { type: "connected"; vendor_id?: string }
  | { type: "message.sent"; contact_id: string; message: Record<string, unknown> }
  | { type: "contact.read"; contact_id: string }
  | { type: "contact.assigned"; contact_id: string; assigned_user_id: string | null }
  | { type: "webhook.received"; processed: { incoming_messages: number; status_updates: number } }
  | { type: "webhook.error"; error: unknown }
  | { type: string; [key: string]: unknown };

export type RealtimeOpts = {
  vendorId: string;
  token: string;
  onEvent?: (e: VendorEvent) => void;
  onOpen?: () => void;
  onClose?: () => void;
};

export function openVendorRealtime(opts: RealtimeOpts): WebSocket {
  const wsBase = API_URL.replace(/^http/, "ws");
  const url = `${wsBase}/ws/vendor/${encodeURIComponent(opts.vendorId)}?token=${encodeURIComponent(opts.token)}`;
  const socket = new WebSocket(url);
  socket.onopen = () => opts.onOpen?.();
  socket.onclose = () => opts.onClose?.();
  socket.onmessage = (msg) => {
    try {
      const data = JSON.parse(msg.data);
      opts.onEvent?.(data as VendorEvent);
    } catch {
      // ignore
    }
  };
  // keepalive
  const interval = setInterval(() => {
    if (socket.readyState === WebSocket.OPEN) socket.send("ping");
  }, 25_000);
  socket.addEventListener("close", () => clearInterval(interval));
  return socket;
}
