import React, { useState } from "react";
import { Box, Button, TextField, Typography, Paper } from "@mui/material";

type Msg = { role: "user" | "assistant"; content: string };

export default function ChatBox(props: {
  placeholder: string;
  onSend: (userInput: string, messages: Msg[], setMessages: (m: Msg[]) => void) => Promise<void>;
}) {
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");

  return (
    <Box>
      <Box display="flex" gap={1} mb={2}>
        <TextField
          fullWidth
          value={input}
          placeholder={props.placeholder}
          onChange={(e) => setInput(e.target.value)}
        />
        <Button
          variant="contained"
          onClick={async () => {
            if (!input.trim()) return;
            const next: Msg[] = [...messages, { role: "user" as const, content: input.trim() }];
            setMessages(next);
            const userText = input.trim();
            setInput("");
            await props.onSend(userText, next, setMessages);
          }}
        >
          Send
        </Button>
        <Button variant="outlined" onClick={() => setMessages([])}>
          Reset Conversation
        </Button>
      </Box>

      {messages.map((m, i) => (
        <Paper key={i} sx={{ p: 1.5, mb: 1 }}>
          <Typography variant="subtitle2">{m.role.toUpperCase()}</Typography>
          <Typography>{m.content}</Typography>
        </Paper>
      ))}
    </Box>
  );
}
