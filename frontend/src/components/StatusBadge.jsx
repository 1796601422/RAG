const LABELS = {
  uploaded: "已上传",
  parsing: "解析中",
  chunking: "切片中",
  embedding: "向量化中",
  ready: "可问答",
  failed: "失败",
};

export default function StatusBadge({ status }) {
  return <span className={`status status-${status}`}>{LABELS[status] || status}</span>;
}

