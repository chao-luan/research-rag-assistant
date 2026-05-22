<script setup>
import axios from 'axios';
import { useToast } from 'primevue/usetoast';
import { ref, computed, onMounted } from 'vue';

const toast = useToast();

const querytext = ref('');
const answerData = ref(null);
const processTime = ref('0.0');
const loading = ref(false);
const metadataCounts = ref([]);
const loadingUrls = ref(false);
const loadingMetadata = ref(false);
const deleting = ref(false);
const urlInput = ref('');
const llm_model = ref('');
const embeddings_model = ref('');
const qdrantStatus = ref(false);
const ollamaStatus = ref(false);
const searchQuery = ref('');
const searchResults = ref([]);
const loadingSearch = ref(false);
const fileInputRef = ref(null);
const loadingUpload = ref(false);
const selectedFiles = ref([]);

const NO_ANSWER_MARKER = '当前知识库中没有检索到足够相关的内容';

const isNoAnswer = computed(() => {
    if (!answerData.value) return false;
    return answerData.value.answer.includes(NO_ANSWER_MARKER);
});

onMounted(() => {
    fetchConfig();
    fetchStatus();
    getMetadataCounts();
});

const getLLM = async () => {
    if (!querytext.value.trim()) {
        toast.add({ severity: 'warn', summary: '提示', detail: '请输入问题', life: 3000 });
        return;
    }
    loading.value = true;
    answerData.value = null;
    try {
        const response = await axios.post('/ask', { question: querytext.value });
        answerData.value = response.data;
        processTime.value = response.data.processing_time;
    } catch (err) {
        console.error('API error:', err);
        toast.add({ severity: 'error', summary: '错误', detail: '获取回答失败', life: 3000 });
    } finally {
        loading.value = false;
    }
};

const submitUrls = async () => {
    if (!urlInput.value.trim()) {
        toast.add({ severity: 'warn', summary: '提示', detail: '请输入至少一个 URL', life: 3000 });
        return;
    }
    loadingUrls.value = true;
    try {
        const urls = urlInput.value.split('\n').map(u => u.trim()).filter(u => u !== '');
        const response = await axios.post('/inject', { urls });
        toast.add({ severity: 'success', summary: '成功', detail: `导入成功，已写入 ${response.data.added_count} 个文本片段`, life: 5000 });
        urlInput.value = '';
        getMetadataCounts();
    } catch (err) {
        console.error('Error submitting URLs:', err);
        toast.add({ severity: 'error', summary: '错误', detail: '导入失败，请检查 URL 是否正确', life: 3000 });
    } finally {
        loadingUrls.value = false;
    }
};

const ALLOWED_EXTS = ['.txt', '.md'];

const onFileChange = (e) => {
    const files = e.target.files;
    if (!files || files.length === 0) {
        selectedFiles.value = [];
        return;
    }
    const file = files[0];
    const ext = '.' + file.name.split('.').pop().toLowerCase();
    if (!ALLOWED_EXTS.includes(ext)) {
        toast.add({ severity: 'warn', summary: '格式不支持', detail: '当前仅支持 .txt / .md 文件', life: 3000 });
        if (fileInputRef.value) fileInputRef.value.value = '';
        selectedFiles.value = [];
        return;
    }
    selectedFiles.value = [file];
};

const triggerFileSelect = () => {
    fileInputRef.value?.click();
};

const uploadFiles = async () => {
    if (selectedFiles.value.length === 0) {
        toast.add({ severity: 'warn', summary: '提示', detail: '请选择文件', life: 3000 });
        return;
    }
    loadingUpload.value = true;
    try {
        const formData = new FormData();
        for (const f of selectedFiles.value) {
            formData.append('files', f);
        }
        const response = await axios.post('/upload', formData, {
            headers: { 'Content-Type': 'multipart/form-data' },
        });
        toast.add({ severity: 'success', summary: '成功', detail: `上传成功，已写入 ${response.data.added_count} 个文本片段`, life: 5000 });
        selectedFiles.value = [];
        if (fileInputRef.value) fileInputRef.value.value = '';
        getMetadataCounts();
    } catch (err) {
        console.error('Error uploading files:', err);
        const detail = err.response?.data?.detail || '文件上传失败';
        toast.add({ severity: 'error', summary: '错误', detail, life: 3000 });
    } finally {
        loadingUpload.value = false;
    }
};

const getMetadataCounts = async () => {
    loadingMetadata.value = true;
    try {
        const response = await axios.get('/metadata/counts');
        const counts = response.data.metadata_counts;
        metadataCounts.value = Object.entries(counts).map(([url, count]) => ({ url, count }))
            .sort((a, b) => b.count - a.count);
    } catch (err) {
        console.error('Error fetching metadata counts:', err);
    } finally {
        loadingMetadata.value = false;
    }
};

const fetchConfig = async () => {
    try {
        const response = await axios.get('/api/config');
        llm_model.value = response.data.llm_model;
        embeddings_model.value = response.data.embeddings_model;
    } catch (err) {
        console.error('Error fetching config:', err);
    }
};

const fetchStatus = async () => {
    try {
        const response = await axios.get('/api/status');
        qdrantStatus.value = response.data.qdrant;
        ollamaStatus.value = response.data.ollama;
    } catch (err) {
        console.error('Error fetching status:', err);
    }
};

const deleteByMetadata = async (url) => {
    deleting.value = true;
    try {
        await axios.post('/delete_by_metadata', { url });
        metadataCounts.value = metadataCounts.value.filter(item => item.url !== url);
        toast.add({ severity: 'success', summary: '成功', detail: `已删除 ${url}`, life: 3000 });
    } catch (err) {
        console.error('Error deleting metadata:', err);
        toast.add({ severity: 'error', summary: '错误', detail: '删除失败', life: 3000 });
    } finally {
        deleting.value = false;
    }
};

const searchKnowledgeBase = async () => {
    if (!searchQuery.value.trim()) {
        toast.add({ severity: 'warn', summary: '提示', detail: '请输入检索关键词', life: 3000 });
        return;
    }
    loadingSearch.value = true;
    searchResults.value = [];
    try {
        const response = await axios.post('/search', { query: searchQuery.value, top_k: 5 });
        searchResults.value = response.data.results;
    } catch (err) {
        console.error('Error searching:', err);
        toast.add({ severity: 'error', summary: '错误', detail: '检索失败', life: 3000 });
    } finally {
        loadingSearch.value = false;
    }
};

const truncateUrl = (url, maxLen = 60) => {
    if (!url) return '';
    return url.length > maxLen ? url.substring(0, maxLen) + '...' : url;
};

const formatFileSize = (bytes) => {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
};
</script>

<template>
    <div class="app-wrapper">
        <div class="container">
            <header class="header">
                <div class="header-left">
                    <h1 class="header-title">科研知识库 RAG 问答助手</h1>
                    <p class="header-subtitle">面向论文阅读、实验记录与技术文档管理的本地 RAG 问答系统</p>
                </div>
                <div class="header-right">
                    <span :class="['status-badge', qdrantStatus ? 'status-ok' : 'status-err']">
                        <span class="status-dot"></span>
                        Qdrant {{ qdrantStatus ? '已连接' : '未连接' }}
                    </span>
                    <span :class="['status-badge', ollamaStatus ? 'status-ok' : 'status-err']">
                        <span class="status-dot"></span>
                        Ollama {{ ollamaStatus ? '在线' : '离线' }}
                    </span>
                </div>
            </header>

            <div class="stats-grid">
                <div class="stat-card">
                    <div class="stat-label">当前模型</div>
                    <div class="stat-value">{{ llm_model || '加载中...' }}</div>
                </div>
                <div class="stat-card">
                    <div class="stat-label">Embedding 模型</div>
                    <div class="stat-value">{{ embeddings_model || '加载中...' }}</div>
                </div>
                <div class="stat-card">
                    <div class="stat-label">最近响应时间</div>
                    <div class="stat-value">{{ processTime }} s</div>
                </div>
                <div class="stat-card">
                    <div class="stat-label">知识库文档数</div>
                    <div class="stat-value">{{ metadataCounts.length }}</div>
                </div>
            </div>

            <!-- Q&A Section -->
            <div class="card">
                <h2 class="card-title"><span class="card-icon">Q</span>知识库问答</h2>
                <form @submit.prevent="getLLM">
                    <div class="input-group">
                        <label class="input-label">输入问题</label>
                        <textarea v-model.trim="querytext" placeholder="请输入您想了解的问题，系统将基于知识库文档进行回答..." class="textarea" rows="3"></textarea>
                    </div>
                    <button type="submit" :disabled="loading" class="btn btn-primary">
                        {{ loading ? '正在思考...' : '提问' }}
                    </button>
                </form>

                <div v-if="answerData" class="result-box">
                    <div class="answer-section">
                        <div class="section-label"><span class="section-icon">&#9998;</span>知识库回答</div>
                        <div class="answer-content">{{ answerData.answer }}</div>
                    </div>

                    <template v-if="!isNoAnswer">
                        <div v-if="answerData.sources && answerData.sources.length" class="sources-section">
                            <div class="section-label"><span class="section-icon">&#128279;</span>参考来源</div>
                            <div class="sources-list">
                                <div v-for="(src, idx) in answerData.sources" :key="idx" class="source-item">
                                    <span class="source-num">{{ idx + 1 }}</span>
                                    <span class="source-url">{{ src }}</span>
                                </div>
                            </div>
                        </div>

                        <div v-if="answerData.snippets && answerData.snippets.length" class="snippets-section">
                            <div class="section-label"><span class="section-icon">&#128196;</span>相关片段</div>
                            <div v-for="(snip, idx) in answerData.snippets" :key="idx" class="snippet-card">
                                <div class="snippet-quote-mark">"</div>
                                <div class="snippet-body">
                                    <div class="snippet-text">{{ snip.content }}</div>
                                    <div class="snippet-meta">
                                        <span class="snippet-chunk">Chunk #{{ idx + 1 }}</span>
                                        <span class="snippet-source-label">{{ snip.source }}</span>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </template>

                    <div v-else class="no-source-hint">
                        无可靠来源：知识库中未找到与该问题相关的文档片段。
                    </div>
                </div>
            </div>

            <!-- Knowledge Import Section -->
            <div class="card">
                <h2 class="card-title"><span class="card-icon">I</span>添加知识来源</h2>

                <div class="input-group">
                    <label class="input-label">URL 导入</label>
                    <textarea v-model="urlInput" placeholder="请输入论文、技术博客或实验记录链接，每行一个 URL" class="textarea" rows="3"></textarea>
                </div>
                <button @click="submitUrls" :disabled="loadingUrls" class="btn btn-success">
                    {{ loadingUrls ? '正在导入...' : '导入知识库' }}
                </button>

                <div class="upload-divider"></div>

                <div class="input-group">
                    <label class="input-label">文件上传</label>
                    <div class="upload-card" @click="triggerFileSelect">
                        <input ref="fileInputRef" type="file" accept=".txt,.md" class="hidden-input" @change="onFileChange" />
                        <div v-if="selectedFiles.length === 0" class="upload-placeholder">
                            <div class="upload-icon-box">
                                <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="#6366f1" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>
                            </div>
                            <div class="upload-main-text">拖拽文件到此处，或点击选择文件</div>
                            <div class="upload-sub-text">支持 .txt / .md，适合论文笔记、实验记录和技术文档</div>
                        </div>
                        <div v-else class="upload-selected">
                            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#059669" stroke-width="2"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>
                            <span class="selected-text">已选择：<strong>{{ selectedFiles[0].name }}</strong>，可点击重新选择</span>
                        </div>
                    </div>
                    <button @click.stop="uploadFiles" :disabled="loadingUpload || selectedFiles.length === 0" class="btn btn-success upload-submit-btn">
                        {{ loadingUpload ? '正在上传...' : '上传文件' }}
                    </button>
                </div>
            </div>

            <!-- Knowledge Base Management -->
            <div class="card">
                <div class="card-header-row">
                    <h2 class="card-title"><span class="card-icon">D</span>知识库文档列表</h2>
                    <button @click="getMetadataCounts" :disabled="loadingMetadata" class="btn btn-small btn-outline">
                        {{ loadingMetadata ? '刷新中...' : '刷新知识库' }}
                    </button>
                </div>
                <div v-if="metadataCounts.length" class="table-wrapper">
                    <table class="data-table">
                        <thead><tr><th>文档来源</th><th>Chunk 数量</th><th>操作</th></tr></thead>
                        <tbody>
                            <tr v-for="item in metadataCounts" :key="item.url">
                                <td class="url-cell" :title="item.url">{{ truncateUrl(item.url) }}</td>
                                <td>{{ item.count }}</td>
                                <td><button @click="deleteByMetadata(item.url)" :disabled="deleting" class="btn btn-danger btn-small">删除</button></td>
                            </tr>
                        </tbody>
                    </table>
                </div>
                <div v-else class="empty-state">暂无文档数据，请先导入知识来源。</div>
            </div>

            <!-- Semantic Search Section -->
            <div class="card">
                <h2 class="card-title"><span class="card-icon">S</span>语义检索测试</h2>
                <div class="input-group">
                    <div class="search-row">
                        <input v-model.trim="searchQuery" placeholder="输入关键词，测试 Qdrant 检索结果" class="input" @keyup.enter="searchKnowledgeBase" />
                        <button @click="searchKnowledgeBase" :disabled="loadingSearch" class="btn btn-primary">
                            {{ loadingSearch ? '检索中...' : '检索知识库' }}
                        </button>
                    </div>
                </div>
                <div v-if="searchResults.length" class="search-results">
                    <div v-for="(result, index) in searchResults" :key="index" class="search-result-item">
                        <div class="result-header">
                            <span class="result-rank">#{{ index + 1 }}</span>
                            <span class="result-source">{{ result.source }}</span>
                        </div>
                        <div class="result-content">{{ result.content }}</div>
                    </div>
                </div>
                <div v-else-if="searchQuery && !loadingSearch" class="empty-state">未找到相关结果</div>
            </div>

            <footer class="footer">
                <div class="tech-stack">
                    <span>FastAPI</span><span>Vue 3</span><span>Qdrant</span><span>Ollama</span><span>LangChain</span>
                </div>
            </footer>
        </div>
    </div>
</template>

<style>
* { margin: 0; padding: 0; box-sizing: border-box; }

body {
    background: linear-gradient(135deg, #f0f4ff 0%, #e8f0fe 50%, #f0e8ff 100%);
    min-height: 100vh;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', sans-serif;
    color: #1a1a2e;
    padding: 0;
}

.app-wrapper { min-height: 100vh; padding: 24px 16px; }
.container { max-width: 960px; margin: 0 auto; }

.header {
    background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 100%);
    border-radius: 16px; padding: 28px 32px; color: white;
    display: flex; justify-content: space-between; align-items: center;
    margin-bottom: 20px; box-shadow: 0 4px 20px rgba(79,70,229,0.3);
}
.header-title { font-size: 24px; font-weight: 700; margin-bottom: 6px; }
.header-subtitle { font-size: 14px; opacity: 0.85; }
.header-right { display: flex; gap: 10px; flex-shrink: 0; }

.status-badge {
    display: inline-flex; align-items: center; gap: 6px;
    padding: 6px 14px; border-radius: 20px; font-size: 13px; font-weight: 500;
    background: rgba(255,255,255,0.15); backdrop-filter: blur(4px);
}
.status-dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
.status-ok .status-dot { background: #4ade80; box-shadow: 0 0 6px rgba(74,222,128,0.6); }
.status-err .status-dot { background: #f87171; }

.stats-grid { display: grid; grid-template-columns: repeat(4,1fr); gap: 14px; margin-bottom: 20px; }
.stat-card {
    background: white; border-radius: 12px; padding: 18px 20px;
    box-shadow: 0 1px 3px rgba(0,0,0,0.06); border: 1px solid #e5e7eb;
}
.stat-label { font-size: 13px; color: #6b7280; margin-bottom: 6px; }
.stat-value { font-size: 16px; font-weight: 700; color: #4f46e5; word-break: break-all; }

.card {
    background: white; border-radius: 14px; padding: 24px 28px; margin-bottom: 18px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.06); border: 1px solid #e5e7eb;
}
.card-title {
    font-size: 17px; font-weight: 600; color: #1a1a2e; margin-bottom: 18px;
    display: flex; align-items: center; gap: 10px;
}
.card-icon {
    display: inline-flex; align-items: center; justify-content: center;
    width: 28px; height: 28px; background: linear-gradient(135deg,#4f46e5,#7c3aed);
    color: white; border-radius: 8px; font-size: 14px; font-weight: 700;
}
.card-header-row { display: flex; justify-content: space-between; align-items: center; margin-bottom: 18px; }
.card-header-row .card-title { margin-bottom: 0; }

.input-group { margin-bottom: 14px; }
.input-label { display: block; font-size: 14px; font-weight: 500; color: #374151; margin-bottom: 6px; }

.textarea {
    width: 100%; padding: 12px 14px; border: 1px solid #d1d5db; border-radius: 10px;
    font-size: 14px; font-family: inherit; resize: vertical;
    transition: border-color 0.2s, box-shadow 0.2s; background: #fafbfc;
}
.textarea:focus { outline: none; border-color: #4f46e5; box-shadow: 0 0 0 3px rgba(79,70,229,0.1); background: white; }

.input {
    width: 100%; padding: 10px 14px; border: 1px solid #d1d5db; border-radius: 10px;
    font-size: 14px; font-family: inherit; transition: border-color 0.2s, box-shadow 0.2s; background: #fafbfc;
}
.input:focus { outline: none; border-color: #4f46e5; box-shadow: 0 0 0 3px rgba(79,70,229,0.1); background: white; }

.search-row { display: flex; gap: 10px; }
.search-row .input { flex: 1; }

.btn {
    display: inline-flex; align-items: center; justify-content: center;
    padding: 10px 22px; border: none; border-radius: 10px;
    font-size: 14px; font-weight: 600; cursor: pointer; transition: all 0.2s; font-family: inherit;
}
.btn:hover { transform: translateY(-1px); box-shadow: 0 4px 12px rgba(0,0,0,0.1); }
.btn:active { transform: translateY(0); }
.btn:disabled { opacity: 0.6; cursor: not-allowed; transform: none; box-shadow: none; }

.btn-primary { background: linear-gradient(135deg,#4f46e5,#6366f1); color: white; }
.btn-primary:hover { background: linear-gradient(135deg,#4338ca,#4f46e5); }
.btn-success { background: linear-gradient(135deg,#059669,#10b981); color: white; }
.btn-success:hover { background: linear-gradient(135deg,#047857,#059669); }
.btn-danger { background: linear-gradient(135deg,#dc2626,#ef4444); color: white; padding: 6px 14px; font-size: 13px; }
.btn-outline { background: white; color: #4f46e5; border: 1px solid #4f46e5; padding: 8px 16px; font-size: 13px; }
.btn-outline:hover { background: #eef2ff; }
.btn-small { padding: 6px 14px; font-size: 13px; }

/* Answer Display */
.result-box { margin-top: 18px; padding-top: 18px; border-top: 1px solid #e5e7eb; }
.section-label {
    font-size: 14px; font-weight: 600; color: #4f46e5; margin-bottom: 10px;
    display: flex; align-items: center; gap: 6px;
}
.section-icon { font-size: 16px; }

.answer-content {
    background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px;
    padding: 18px 20px; font-size: 14px; line-height: 1.8;
    white-space: pre-wrap; word-break: break-word; color: #1e293b;
    max-height: 500px; overflow-y: auto;
}
.answer-section { margin-bottom: 20px; }
.sources-section { margin-bottom: 20px; }
.sources-list { display: flex; flex-direction: column; gap: 6px; }
.source-item {
    display: flex; align-items: center; gap: 10px;
    padding: 8px 12px; background: #eef2ff; border-radius: 8px; font-size: 13px;
}
.source-num {
    display: inline-flex; align-items: center; justify-content: center;
    width: 22px; height: 22px; background: #4f46e5; color: white;
    border-radius: 50%; font-size: 12px; font-weight: 700; flex-shrink: 0;
}
.source-url { color: #4338ca; word-break: break-all; font-size: 13px; }

.no-source-hint {
    margin-top: 16px; padding: 14px 18px; background: #fef9c3; border: 1px solid #fde68a;
    border-radius: 10px; font-size: 13px; color: #92400e; text-align: center;
}

/* Snippet quote cards */
.snippets-section { margin-bottom: 8px; }
.snippet-card {
    display: flex; gap: 12px; padding: 14px 16px; margin-bottom: 10px;
    background: #f8fafc; border: 1px solid #e2e8f0; border-left: 3px solid #6366f1;
    border-radius: 0 10px 10px 0;
}
.snippet-quote-mark {
    font-size: 36px; line-height: 1; color: #c7d2fe; font-family: Georgia, serif;
    flex-shrink: 0; margin-top: -4px;
}
.snippet-body { flex: 1; min-width: 0; }
.snippet-text {
    font-size: 13px; line-height: 1.7; color: #334155;
    display: -webkit-box; -webkit-line-clamp: 5; -webkit-box-orient: vertical; overflow: hidden;
}
.snippet-meta {
    display: flex; align-items: center; gap: 12px; margin-top: 8px;
    padding-top: 8px; border-top: 1px solid #e5e7eb;
}
.snippet-chunk {
    font-size: 11px; font-weight: 700; color: #6366f1;
    background: #eef2ff; padding: 2px 8px; border-radius: 4px;
}
.snippet-source-label {
    font-size: 11px; color: #94a3b8; overflow: hidden;
    text-overflow: ellipsis; white-space: nowrap;
}

/* File Upload Card */
.upload-divider { height: 1px; background: #e5e7eb; margin: 22px 0; }
.hidden-input { display: none; }
.upload-card {
    border: 2px dashed #c7d2fe; border-radius: 12px; padding: 28px 20px;
    cursor: pointer; transition: all 0.2s; background: #fafbff; text-align: center;
}
.upload-card:hover { border-color: #6366f1; background: #eef2ff; }
.upload-placeholder { display: flex; flex-direction: column; align-items: center; gap: 8px; }
.upload-icon-box {
    width: 52px; height: 52px; border-radius: 12px; background: #eef2ff;
    display: flex; align-items: center; justify-content: center; margin-bottom: 4px;
}
.upload-main-text { font-size: 15px; font-weight: 600; color: #4338ca; }
.upload-sub-text { font-size: 12px; color: #94a3b8; }
.upload-file-list { text-align: left; }
.upload-file-item {
    display: flex; align-items: center; gap: 10px; padding: 8px 12px;
    background: white; border: 1px solid #e5e7eb; border-radius: 8px; margin-bottom: 6px;
}
.file-icon { flex-shrink: 0; display: flex; }
.file-name { flex: 1; font-size: 13px; font-weight: 500; color: #1e293b; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.file-size { font-size: 12px; color: #94a3b8; flex-shrink: 0; }
.file-remove {
    background: none; border: none; cursor: pointer; color: #94a3b8; padding: 2px;
    border-radius: 4px; display: flex; transition: all 0.15s;
}
.file-remove:hover { color: #ef4444; background: #fef2f2; }
.upload-add-more { font-size: 12px; color: #94a3b8; text-align: center; margin-top: 8px; }
.upload-selected {
    display: flex; align-items: center; justify-content: center; gap: 10px;
    padding: 8px 0;
}
.selected-text { font-size: 14px; color: #374151; }
.selected-text strong { color: #059669; }
.upload-submit-btn { margin-top: 12px; }

/* Table */
.table-wrapper { overflow-x: auto; }
.data-table { width: 100%; border-collapse: collapse; font-size: 14px; }
.data-table th {
    background: #f1f5f9; padding: 10px 14px; text-align: left;
    font-weight: 600; color: #475569; border-bottom: 2px solid #e2e8f0;
}
.data-table td { padding: 10px 14px; border-bottom: 1px solid #f1f5f9; color: #334155; }
.data-table tr:hover td { background: #f8fafc; }
.url-cell {
    max-width: 500px; overflow: hidden; text-overflow: ellipsis;
    white-space: nowrap; color: #4f46e5; font-size: 13px;
}
.empty-state { text-align: center; padding: 32px; color: #9ca3af; font-size: 14px; }

/* Search Results */
.search-results { margin-top: 16px; }
.search-result-item {
    border: 1px solid #e5e7eb; border-radius: 10px;
    padding: 14px 16px; margin-bottom: 10px; background: #fafbfc;
}
.result-header { display: flex; align-items: center; gap: 10px; margin-bottom: 8px; }
.result-rank { font-weight: 700; color: #4f46e5; font-size: 13px; }
.result-source { font-size: 12px; color: #6b7280; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.result-content {
    font-size: 13px; line-height: 1.6; color: #374151;
    display: -webkit-box; -webkit-line-clamp: 4; -webkit-box-orient: vertical; overflow: hidden;
}

.footer { text-align: center; padding: 24px 0 8px; }
.tech-stack { display: flex; justify-content: center; gap: 16px; flex-wrap: wrap; }
.tech-stack span {
    font-size: 12px; color: #9ca3af; background: white;
    padding: 4px 12px; border-radius: 6px; border: 1px solid #e5e7eb;
}

@media (max-width: 768px) {
    .header { flex-direction: column; gap: 12px; text-align: center; }
    .header-right { flex-wrap: wrap; justify-content: center; }
    .stats-grid { grid-template-columns: repeat(2,1fr); }
    .search-row { flex-direction: column; }
    .container { padding: 0 4px; }
}
</style>
