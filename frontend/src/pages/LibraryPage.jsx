import StatusBadge from "../components/StatusBadge";
import { deleteDocument, reindexDocument } from "../services/api";

export default function LibraryPage({ documents, loading, onRefresh }) {
  async function handleReindex(documentId) {
    try {
      await reindexDocument(documentId);
      onRefresh?.();
    } catch (error) {
      window.alert(error.message);
    }
  }

  async function handleDelete(documentId, filename) {
    const confirmed = window.confirm(`确认删除文档“${filename}”吗？这会同时删除索引数据。`);
    if (!confirmed) {
      return;
    }
    try {
      await deleteDocument(documentId);
      onRefresh?.();
    } catch (error) {
      window.alert(error.message);
    }
  }

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h2>知识库列表</h2>
          <p>这里会显示文档状态、切片数量，以及重建索引和删除入口。</p>
        </div>
        <button className="ghost-button" onClick={onRefresh}>
          刷新
        </button>
      </div>

      <div className="table-card">
        <table>
          <thead>
            <tr>
              <th>文件名</th>
              <th>类型</th>
              <th>状态</th>
              <th>Chunk 数</th>
              <th>更新时间</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr>
                <td colSpan="6">加载中...</td>
              </tr>
            ) : documents.length === 0 ? (
              <tr>
                <td colSpan="6">还没有文档，先上传一份试试。</td>
              </tr>
            ) : (
              documents.map((item) => (
                <tr key={item.id}>
                  <td>{item.filename}</td>
                  <td>{item.file_type}</td>
                  <td>
                    <StatusBadge status={item.status} />
                    {item.error_message ? <p className="error-text">{item.error_message}</p> : null}
                  </td>
                  <td>{item.chunk_count}</td>
                  <td>{new Date(item.updated_at).toLocaleString("zh-CN")}</td>
                  <td>
                    <button className="ghost-button" onClick={() => handleReindex(item.id)}>
                      重建索引
                    </button>
                    <button
                      className="ghost-button"
                      onClick={() => handleDelete(item.id, item.filename)}
                      style={{ marginLeft: "0.5rem" }}
                    >
                      删除
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
