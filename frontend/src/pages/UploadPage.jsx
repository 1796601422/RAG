import { useState } from "react";

import { uploadDocument } from "../services/api";

export default function UploadPage({ onUploaded }) {
  const [selectedFile, setSelectedFile] = useState(null);
  const [message, setMessage] = useState("");
  const [uploading, setUploading] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    if (!selectedFile) {
      setMessage("请选择要上传的文档");
      return;
    }

    setUploading(true);
    try {
      const result = await uploadDocument(selectedFile);
      setMessage(`上传成功，文档 ID: ${result.document_id}`);
      setSelectedFile(null);
      event.target.reset();
      onUploaded?.();
    } catch (error) {
      setMessage(error.message);
    } finally {
      setUploading(false);
    }
  }

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h2>文档上传</h2>
          <p>支持 PDF、Word、Markdown、TXT，上传后会自动开始后台索引。</p>
        </div>
      </div>
      <form className="upload-form" onSubmit={handleSubmit}>
        <label className="upload-dropzone">
          <input
            type="file"
            accept=".pdf,.docx,.md,.txt"
            onChange={(event) => setSelectedFile(event.target.files?.[0] || null)}
          />
          <span>{selectedFile ? selectedFile.name : "点击选择文档"}</span>
        </label>
        <button type="submit" disabled={uploading}>
          {uploading ? "上传中..." : "上传并建立索引"}
        </button>
      </form>
      {message ? <p className="notice">{message}</p> : null}
    </section>
  );
}

