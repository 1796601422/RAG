import { useEffect, useState } from "react";

import CitationModal from "../components/CitationModal";
import { askQuestion, fetchChunk, streamQuestion } from "../services/api";

export default function ChatPage() {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [meta, setMeta] = useState(null);
  const [topK, setTopK] = useState(5);
  const [useStreaming, setUseStreaming] = useState(true);
  const [streaming, setStreaming] = useState(false);
  const [error, setError] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [chunkDetail, setChunkDetail] = useState(null);
  const [eventSource, setEventSource] = useState(null);

  useEffect(() => {
    return () => {
      eventSource?.close();
    };
  }, [eventSource]);

  async function handleOpenCitation(chunkId) {
    try {
      const detail = await fetchChunk(chunkId);
      setChunkDetail(detail);
      setModalOpen(true);
    } catch (fetchError) {
      setError(fetchError.message);
    }
  }

  function handleAsk(event) {
    event.preventDefault();
    if (!question.trim()) {
      setError("请输入问题");
      return;
    }
    eventSource?.close();
    setError("");
    setAnswer("");
    setMeta(null);
    setStreaming(true);

    if (!useStreaming) {
      askQuestion({ question, topK })
        .then((payload) => {
          setAnswer(payload.answer || "");
          setMeta(payload);
          setStreaming(false);
          setEventSource(null);
        })
        .catch((requestError) => {
          setError(requestError.message);
          setStreaming(false);
          setEventSource(null);
        });
      return;
    }

    const source = streamQuestion({
      question,
      topK,
      onToken: ({ content }) => {
        setAnswer((current) => current + content);
      },
      onMeta: (payload) => {
        setMeta(payload);
      },
      onError: (message) => {
        setError(message);
        setStreaming(false);
        setEventSource(null);
      },
      onDone: () => {
        setStreaming(false);
        setEventSource(null);
      },
    });

    setEventSource(source);
  }

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h2>问答工作台</h2>
          <p>流式回答会严格依赖知识库证据，命中片段会以 citations 展示。</p>
        </div>
      </div>

      <form className="chat-form" onSubmit={handleAsk}>
        <textarea
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder="请输入你的问题，例如：这篇文档如何分析 2021 年北方沙尘天气路径？"
        />
        <div className="advanced-settings">
          <label className="setting-item">
            <span>Top-K</span>
            <input
              type="range"
              min="1"
              max="10"
              value={topK}
              onChange={(event) => setTopK(Number(event.target.value))}
            />
            <strong>{topK}</strong>
          </label>
          <label className="setting-item checkbox-item">
            <input
              type="checkbox"
              checked={useStreaming}
              onChange={(event) => setUseStreaming(event.target.checked)}
            />
            <span>启用流式回答</span>
          </label>
        </div>
        <div className="chat-actions">
          <button type="submit" disabled={streaming}>
            {streaming ? "回答生成中..." : "开始问答"}
          </button>
        </div>
      </form>

      {error ? <p className="error-banner">{error}</p> : null}

      <div className="answer-card">
        <div className="answer-header">
          <h3>回答结果</h3>
          {meta ? <span>置信度：{meta.confidence}</span> : null}
        </div>
        <p className="answer-text">{answer || "这里会显示模型回答。"}</p>
        {meta?.fallback_reason ? <p className="notice">{meta.fallback_reason}</p> : null}
      </div>

      <div className="citation-grid">
        {(meta?.citations || []).map((item) => (
          <button key={item.chunk_id} className="citation-card" onClick={() => handleOpenCitation(item.chunk_id)}>
            <div className="citation-card-top">
              <strong>{item.filename}</strong>
              <span>score {item.score}</span>
            </div>
            <p>{item.excerpt}</p>
            <small>
              {item.page_no ? `页码 ${item.page_no}` : "无页码"}
              {item.section_title ? ` · ${item.section_title}` : ""}
            </small>
          </button>
        ))}
      </div>

      <CitationModal detail={chunkDetail} open={modalOpen} onClose={() => setModalOpen(false)} />
    </section>
  );
}
