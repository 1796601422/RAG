import { useEffect, useState } from "react";

import LibraryPage from "./pages/LibraryPage";
import UploadPage from "./pages/UploadPage";
import ChatPage from "./pages/ChatPage";
import { fetchDocuments } from "./services/api";

const TABS = [
  { id: "upload", label: "文档上传" },
  { id: "library", label: "知识库列表" },
  { id: "chat", label: "问答工作台" },
];

export default function App() {
  const [activeTab, setActiveTab] = useState("upload");
  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(false);

  async function loadDocuments() {
    setLoading(true);
    try {
      const items = await fetchDocuments();
      setDocuments(items);
    } catch (error) {
      console.error(error);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadDocuments();
    const timer = window.setInterval(loadDocuments, 4000);
    return () => window.clearInterval(timer);
  }, []);

  const readyCount = documents.filter((item) => item.status === "ready").length;

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="eyebrow">Private RAG MVP</span>
          <h1>私有知识中枢</h1>
          <p>上传文档、后台索引、可靠问答与引用溯源一体化完成。</p>
        </div>

        <div className="sidebar-stats">
          <div>
            <strong>{documents.length}</strong>
            <span>文档总数</span>
          </div>
          <div>
            <strong>{readyCount}</strong>
            <span>可问答文档</span>
          </div>
        </div>

        <nav className="nav-list">
          {TABS.map((tab) => (
            <button
              key={tab.id}
              className={tab.id === activeTab ? "nav-item active" : "nav-item"}
              onClick={() => setActiveTab(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </nav>
      </aside>

      <main className="content">
        {activeTab === "upload" ? <UploadPage onUploaded={loadDocuments} /> : null}
        {activeTab === "library" ? (
          <LibraryPage documents={documents} loading={loading} onRefresh={loadDocuments} />
        ) : null}
        {activeTab === "chat" ? <ChatPage /> : null}
      </main>
    </div>
  );
}
