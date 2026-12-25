import { RouteGuard } from "@/components/auth/route-guard";
import { ChatWorkspace } from "@/components/chat/chat-workspace";

export default function ChatPage() {
  return (
    <RouteGuard allowedRoles={["student", "lecturer", "stakeholder", "guest"]}>
      <ChatWorkspace />
    </RouteGuard>
  );
}
