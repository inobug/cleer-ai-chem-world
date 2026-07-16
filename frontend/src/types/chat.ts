export type ChatRole = "assistant" | "user"

export interface ChatMessage {
  id: string
  role: ChatRole
  content: string
  createdAt: string
  kind?: "message" | "prediction"
}
