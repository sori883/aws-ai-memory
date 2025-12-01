import { NextRequest, NextResponse } from "next/server";

export async function POST(request: NextRequest) {
  try {
    const { content, sessionId } = await request.json();

    if (!content || typeof content !== "string") {
      return NextResponse.json(
        { error: "コンテンツが必要です" },
        { status: 400 }
      );
    }


    return await fetchBackendAPI(content, sessionId);
  } catch (error) {
    console.error("Error:", error);
    return NextResponse.json(
      { error: "ストリーミングの生成に失敗しました" },
      { status: 500 }
    );
  }
}

async function fetchBackendAPI(content: string, sessionId: string) {
  const response = await fetch(process.env.BACKEND_URL!, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ message: content, session_id: sessionId, user_id: "sori883" }),
  });

  if (!response.ok) {
    console.log(response)
    throw new Error(`API request failed with status ${response.status}`);
  }

  if (!response.body) {
    throw new Error("No response stream received");
  }

  const encoder = new TextEncoder();
  const stream = new ReadableStream({
    async start(controller) {
      try {
        const reader = response.body?.getReader();
        const decoder = new TextDecoder();

        if (!reader) {
          throw new Error("No reader available");
        }

        while (true) {
          const { done, value } = await reader.read();

          if (done) {
            console.log("Stream completed");
            break;
          }

          const text = decoder.decode(value, { stream: true });
          console.log("Received chunk:", text);
          controller.enqueue(encoder.encode(text));
        }

        controller.close();
      } catch (error) {
        console.error("Stream error:", error);
        controller.error(error);
      }
    },
  });

  return new Response(stream, {
    headers: {
      "Content-Type": "text/plain; charset=utf-8",
      "Transfer-Encoding": "chunked",
    },
  });
}
