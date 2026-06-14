const state = {
    sessionId: null,
    filename: null,
    currentData: [],
    analysis: null,
    canUndo: false,
    canRedo: false,
    changeLog: []
};

const api = {
    async request(url, options = {}) {
        const headers = {
            'Content-Type': 'application/json',
            ...(state.sessionId ? { 'X-Session-Id': state.sessionId } : {})
        };
        
        const response = await fetch(url, {
            ...options,
            headers: { ...headers, ...options.headers }
        });
        
        if (!response.ok) {
            const error = await response.json().catch(() => ({ detail: '请求失败' }));
            throw new Error(error.detail || `HTTP ${response.status}`);
        }
        
        return response.json();
    },

    async uploadFile(file) {
        const formData = new FormData();
        formData.append('file', file);
        
        const response = await fetch('/api/upload', {
            method: 'POST',
            headers: state.sessionId ? { 'X-Session-Id': state.sessionId } : {},
            body: formData
        });
        
        if (!response.ok) {
            const error = await response.json().catch(() => ({ detail: '上传失败' }));
            throw new Error(error.detail || `HTTP ${response.status}`);
        }
        
        return response.json();
    },

    async getData() {
        return this.request('/api/data');
    },

    async fillMissing(params) {
        return this.request('/api/clean/fill-missing', {
            method: 'POST',
            body: JSON.stringify(params)
        });
    },

    async removeDuplicates() {
        return this.request('/api/clean/remove-duplicates', {
            method: 'POST'
        });
    },

    async changeDtype(params) {
        return this.request('/api/clean/change-dtype', {
            method: 'POST',
            body: JSON.stringify(params)
        });
    },

    async standardizeDates(params) {
        return this.request('/api/clean/standardize-dates', {
            method: 'POST',
            body: JSON.stringify(params)
        });
    },

    async trimSpaces(params) {
        return this.request('/api/clean/trim-spaces', {
            method: 'POST',
            body: JSON.stringify(params)
        });
    },

    async oneClickClean(params) {
        return this.request('/api/clean/one-click', {
            method: 'POST',
            body: JSON.stringify(params)
        });
    },

    async batchReplace(params) {
        return this.request('/api/advanced/batch-replace', {
            method: 'POST',
            body: JSON.stringify(params)
        });
    },

    async regexExtract(params) {
        return this.request('/api/advanced/regex-extract', {
            method: 'POST',
            body: JSON.stringify(params)
        });
    },

    async splitColumn(params) {
        return this.request('/api/advanced/split-column', {
            method: 'POST',
            body: JSON.stringify(params)
        });
    },

    async mergeColumns(params) {
        return this.request('/api/advanced/merge-columns', {
            method: 'POST',
            body: JSON.stringify(params)
        });
    },

    async pivotTable(params) {
        return this.request('/api/advanced/pivot', {
            method: 'POST',
            body: JSON.stringify(params)
        });
    },

    async undo() {
        return this.request('/api/undo', { method: 'POST' });
    },

    async redo() {
        return this.request('/api/redo', { method: 'POST' });
    },

    async reset() {
        return this.request('/api/reset', { method: 'POST' });
    },

    async getReport(format = 'text') {
        const response = await fetch(`/api/report?format=${format}`, {
            headers: { 'X-Session-Id': state.sessionId }
        });
        if (!response.ok) throw new Error('获取报告失败');
        return response.json();
    },

    downloadFile(format) {
        const link = document.createElement('a');
        link.href = `/api/export?format=${format}`;
        link.setAttribute('download', '');
        link.setAttribute('target', '_blank');
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
    },

    downloadReport() {
        const link = document.createElement('a');
        link.href = `/api/report?format=download`;
        link.setAttribute('download', '');
        link.setAttribute('target', '_blank');
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
    }
};

function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.textContent = message;
    container.appendChild(toast);
    
    setTimeout(() => {
        toast.remove();
    }, 3000);
}

function formatValue(value) {
    if (value === null || value === undefined) {
        return '<span class="missing-value">—</span>';
    }
    if (typeof value === 'number') {
        if (Number.isInteger(value)) return value;
        return value.toFixed(4).replace(/\.?0+$/, '');
    }
    return String(value);
}

function renderTable(data) {
    if (!data || data.length === 0) {
        document.getElementById('data-preview').style.display = 'none';
        document.getElementById('empty-state').style.display = 'flex';
        return;
    }
    
    document.getElementById('empty-state').style.display = 'none';
    document.getElementById('data-preview').style.display = 'block';
    
    const columns = Object.keys(data[0]);
    const thead = document.getElementById('table-head');
    const tbody = document.getElementById('table-body');
    
    thead.innerHTML = `<tr>${columns.map(col => `<th>${col}</th>`).join('')}</tr>`;
    
    tbody.innerHTML = data.map(row => 
        `<tr>${columns.map(col => `<td>${formatValue(row[col])}</td>`).join('')}</tr>`
    ).join('');
    
    document.getElementById('preview-count').textContent = `显示前 ${data.length} 行 / 共 ${state.analysis?.rows_count || 0} 行`;
}

function renderAnalysis(analysis) {
    if (!analysis) return;
    
    state.analysis = analysis;
    
    document.getElementById('stat-rows').textContent = analysis.rows_count.toLocaleString();
    document.getElementById('stat-cols').textContent = analysis.columns_count;
    document.getElementById('stat-missing').textContent = analysis.total_missing_cells.toLocaleString();
    document.getElementById('stat-duplicates').textContent = analysis.duplicate_rows_count.toLocaleString();
    document.getElementById('stat-outliers').textContent = analysis.total_outliers_count.toLocaleString();
    document.getElementById('stat-memory').textContent = `${analysis.memory_usage} MB`;
    
    const columnsList = document.getElementById('columns-list');
    columnsList.innerHTML = '';
    
    for (const [name, info] of Object.entries(analysis.columns)) {
        const item = document.createElement('div');
        item.className = 'column-item';
        
        const badges = [
            `<span class="column-badge badge-type">${info.inferred_type}</span>`
        ];
        
        if (info.missing_count > 0) {
            badges.push(`<span class="column-badge badge-missing">缺失 ${info.missing_count} (${info.missing_percentage}%)</span>`);
        }
        
        badges.push(`<span class="column-badge badge-unique">唯一 ${info.unique_count}</span>`);
        
        if (info.outlier_count !== null && info.outlier_count > 0) {
            badges.push(`<span class="column-badge badge-missing">异常 ${info.outlier_count}</span>`);
        }
        
        item.innerHTML = `
            <div class="column-name">${name}</div>
            <div class="column-meta">${badges.join('')}</div>
        `;
        columnsList.appendChild(item);
    }
    
    populateColumnSelects();
}

function populateColumnSelects() {
    if (!state.analysis) return;
    
    const columns = Object.keys(state.analysis.columns);
    
    const selectElements = [
        'fill-columns', 'dtype-column', 'date-columns', 'trim-columns',
        'replace-column', 'regex-source-column', 'split-source-column',
        'merge-source-columns', 'pivot-index', 'pivot-columns', 'pivot-values'
    ];
    
    selectElements.forEach(id => {
        const select = document.getElementById(id);
        if (!select) return;
        
        const isMultiple = select.multiple;
        const currentValues = isMultiple ? Array.from(select.selectedOptions).map(o => o.value) : select.value;
        
        select.innerHTML = columns.map(col => 
            `<option value="${col}">${col}</option>`
        ).join('');
        
        if (isMultiple && currentValues.length > 0) {
            Array.from(select.options).forEach(opt => {
                opt.selected = currentValues.includes(opt.value);
            });
        } else if (!isMultiple && currentValues) {
            select.value = currentValues;
        }
    });
    
    const filterColumns = document.querySelectorAll('.filter-column');
    filterColumns.forEach(select => {
        const currentValue = select.value;
        select.innerHTML = columns.map(col => 
            `<option value="${col}">${col}</option>`
        ).join('');
        if (currentValue) select.value = currentValue;
    });
}

function renderChangeLog(changeLog) {
    const container = document.getElementById('change-log');
    if (!container) return;
    
    state.changeLog = changeLog || [];
    
    if (state.changeLog.length === 0) {
        document.getElementById('change-log-section').style.display = 'none';
        return;
    }
    
    document.getElementById('change-log-section').style.display = 'block';
    
    container.innerHTML = state.changeLog.map((record, index) => {
        const time = new Date(record.timestamp * 1000).toLocaleTimeString();
        return `
            <div class="change-item">
                <div class="change-op">#${index + 1} ${record.operation}</div>
                <div class="change-desc">${record.description}</div>
                <div class="change-meta">${time} · 影响 ${record.affected_rows} 行</div>
            </div>
        `;
    }).reverse().join('');
}

function updateUndoRedoButtons(canUndo, canRedo) {
    state.canUndo = canUndo;
    state.canRedo = canRedo;
    document.getElementById('btn-undo').disabled = !canUndo;
    document.getElementById('btn-redo').disabled = !canRedo;
    document.getElementById('btn-reset').disabled = !canUndo && !canRedo && state.changeLog.length === 0;
}

function updateUI(data) {
    if (data.preview) {
        state.currentData = data.preview;
        renderTable(data.preview);
    }
    if (data.analysis) {
        renderAnalysis(data.analysis);
    }
    if (data.change_log) {
        renderChangeLog(data.change_log);
    }
    if (data.can_undo !== undefined) {
        updateUndoRedoButtons(data.can_undo, data.can_redo);
    }
}

async function handleFileUpload(file) {
    try {
        showToast('正在上传文件...', 'info');
        const result = await api.uploadFile(file);
        state.sessionId = result.session_id;
        state.filename = result.filename;
        
        document.getElementById('filename-display').textContent = result.filename;
        document.getElementById('filename-display').style.display = 'block';
        
        document.getElementById('upload-section').style.display = 'none';
        document.getElementById('analysis-section').style.display = 'block';
        document.getElementById('operations-section').style.display = 'block';
        document.getElementById('export-section').style.display = 'block';
        document.getElementById('btn-undo').disabled = false;
        document.getElementById('btn-redo').disabled = false;
        document.getElementById('btn-reset').disabled = false;
        
        updateUI(result);
        showToast('文件上传成功！', 'success');
    } catch (error) {
        showToast(`上传失败: ${error.message}`, 'error');
    }
}

async function executeOperation(operationName, apiCall, successMessage) {
    try {
        showToast('正在处理...', 'info');
        const result = await apiCall();
        
        if (result.affected_rows === 0) {
            showToast('没有数据需要处理', 'warning');
            return;
        }
        
        updateUI(result);
        showToast(successMessage || `${operationName} 成功！影响 ${result.affected_rows} 行`, 'success');
    } catch (error) {
        showToast(`${operationName} 失败: ${error.message}`, 'error');
    }
}

function setupEventListeners() {
    const fileInput = document.getElementById('file-input');
    const uploadArea = document.getElementById('upload-area');
    
    uploadArea.addEventListener('click', () => fileInput.click());
    
    uploadArea.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadArea.classList.add('dragover');
    });
    
    uploadArea.addEventListener('dragleave', () => {
        uploadArea.classList.remove('dragover');
    });
    
    uploadArea.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadArea.classList.remove('dragover');
        const file = e.dataTransfer.files[0];
        if (file) handleFileUpload(file);
    });
    
    fileInput.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) handleFileUpload(file);
    });
    
    document.getElementById('fill-method').addEventListener('change', (e) => {
        document.getElementById('custom-value-row').style.display = 
            e.target.value === 'custom' ? 'block' : 'none';
    });
    
    document.getElementById('one-click-fill-method').addEventListener('change', (e) => {
        document.getElementById('one-click-custom-row').style.display = 
            e.target.value === 'custom' ? 'block' : 'none';
    });
    
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const tab = btn.dataset.tab;
            document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
            document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
            btn.classList.add('active');
            document.getElementById(`tab-${tab}`).classList.add('active');
        });
    });
    
    document.getElementById('btn-one-click').addEventListener('click', () => {
        document.getElementById('one-click-modal').style.display = 'flex';
    });
    
    document.getElementById('close-one-click').addEventListener('click', () => {
        document.getElementById('one-click-modal').style.display = 'none';
    });
    
    document.getElementById('cancel-one-click').addEventListener('click', () => {
        document.getElementById('one-click-modal').style.display = 'none';
    });
    
    document.getElementById('confirm-one-click').addEventListener('click', () => {
        const fillMethod = document.getElementById('one-click-fill-method').value;
        const params = {
            fill_method: fillMethod,
            custom_fill_value: fillMethod === 'custom' ? document.getElementById('one-click-custom-value').value : null,
            remove_duplicates: document.getElementById('one-click-remove-duplicates').checked,
            fix_dtypes: document.getElementById('one-click-fix-dtypes').checked,
            standardize_dates: document.getElementById('one-click-standardize-dates').checked,
            trim_spaces: document.getElementById('one-click-trim-spaces').checked
        };
        
        document.getElementById('one-click-modal').style.display = 'none';
        executeOperation('一键清洗', () => api.oneClickClean(params), '一键清洗完成！');
    });
    
    document.getElementById('btn-fill-missing').addEventListener('click', () => {
        const method = document.getElementById('fill-method').value;
        const columnsSelect = document.getElementById('fill-columns');
        const columns = Array.from(columnsSelect.selectedOptions).map(o => o.value);
        
        const params = {
            method,
            columns: columns.length > 0 ? columns : null,
            custom_value: method === 'custom' ? document.getElementById('custom-value').value : null
        };
        
        executeOperation('填充缺失值', () => api.fillMissing(params));
    });
    
    document.getElementById('btn-remove-duplicates').addEventListener('click', () => {
        if (!confirm('确定要删除所有重复行吗？')) return;
        executeOperation('删除重复行', () => api.removeDuplicates());
    });
    
    document.getElementById('btn-change-dtype').addEventListener('click', () => {
        const params = {
            column: document.getElementById('dtype-column').value,
            new_type: document.getElementById('dtype-new').value
        };
        executeOperation('转换数据类型', () => api.changeDtype(params));
    });
    
    document.getElementById('btn-standardize-dates').addEventListener('click', () => {
        const columnsSelect = document.getElementById('date-columns');
        const columns = Array.from(columnsSelect.selectedOptions).map(o => o.value);
        
        const params = {
            target_format: document.getElementById('date-format').value,
            columns: columns.length > 0 ? columns : null
        };
        executeOperation('标准化日期', () => api.standardizeDates(params));
    });
    
    document.getElementById('btn-trim-spaces').addEventListener('click', () => {
        const columnsSelect = document.getElementById('trim-columns');
        const columns = Array.from(columnsSelect.selectedOptions).map(o => o.value);
        
        const params = {
            columns: columns.length > 0 ? columns : null
        };
        executeOperation('去除空格', () => api.trimSpaces(params));
    });
    
    document.getElementById('btn-add-filter').addEventListener('click', () => {
        const container = document.getElementById('filter-conditions');
        const firstFilter = container.querySelector('.filter-condition');
        const newFilter = firstFilter.cloneNode(true);
        
        newFilter.querySelectorAll('input').forEach(input => input.value = '');
        
        const removeBtn = newFilter.querySelector('.remove-filter');
        removeBtn.addEventListener('click', () => newFilter.remove());
        
        container.appendChild(newFilter);
        populateColumnSelects();
    });
    
    document.querySelectorAll('.remove-filter').forEach(btn => {
        btn.addEventListener('click', (e) => {
            const container = document.getElementById('filter-conditions');
            if (container.querySelectorAll('.filter-condition').length > 1) {
                e.target.closest('.filter-condition').remove();
            }
        });
    });
    
    document.getElementById('btn-batch-replace').addEventListener('click', () => {
        const filterConditions = [];
        document.querySelectorAll('.filter-condition').forEach(filter => {
            const column = filter.querySelector('.filter-column').value;
            const operator = filter.querySelector('.filter-operator').value;
            const value = filter.querySelector('.filter-value').value;
            
            if (column && operator) {
                filterConditions.push({ column, operator, value });
            }
        });
        
        if (filterConditions.length === 0) {
            showToast('请至少添加一个筛选条件', 'warning');
            return;
        }
        
        const params = {
            filter_conditions: filterConditions,
            replace_column: document.getElementById('replace-column').value,
            new_value: document.getElementById('replace-value').value
        };
        
        executeOperation('批量替换', () => api.batchReplace(params));
    });
    
    document.getElementById('btn-regex-extract').addEventListener('click', () => {
        const params = {
            source_column: document.getElementById('regex-source-column').value,
            pattern: document.getElementById('regex-pattern').value,
            new_column: document.getElementById('regex-new-column').value,
            group: parseInt(document.getElementById('regex-group').value)
        };
        
        if (!params.pattern) {
            showToast('请输入正则表达式', 'warning');
            return;
        }
        if (!params.new_column) {
            showToast('请输入新列名', 'warning');
            return;
        }
        
        executeOperation('正则提取', () => api.regexExtract(params));
    });
    
    document.getElementById('btn-split-column').addEventListener('click', () => {
        const newColumnsStr = document.getElementById('split-new-columns').value;
        const newColumns = newColumnsStr.split(',').map(s => s.trim()).filter(s => s);
        
        if (newColumns.length < 2) {
            showToast('请输入至少2个新列名', 'warning');
            return;
        }
        
        const params = {
            source_column: document.getElementById('split-source-column').value,
            delimiter: document.getElementById('split-delimiter').value,
            new_columns: newColumns,
            keep_original: document.getElementById('split-keep-original').checked
        };
        
        executeOperation('列拆分', () => api.splitColumn(params));
    });
    
    document.getElementById('btn-merge-columns').addEventListener('click', () => {
        const sourceColumns = Array.from(document.getElementById('merge-source-columns').selectedOptions)
            .map(o => o.value);
        
        if (sourceColumns.length < 2) {
            showToast('请至少选择2个列进行合并', 'warning');
            return;
        }
        
        const newColumn = document.getElementById('merge-new-column').value;
        if (!newColumn) {
            showToast('请输入新列名', 'warning');
            return;
        }
        
        const params = {
            source_columns: sourceColumns,
            new_column: newColumn,
            separator: document.getElementById('merge-separator').value,
            keep_original: document.getElementById('merge-keep-original').checked
        };
        
        executeOperation('列合并', () => api.mergeColumns(params));
    });
    
    document.getElementById('btn-pivot').addEventListener('click', () => {
        const index = Array.from(document.getElementById('pivot-index').selectedOptions).map(o => o.value);
        const columns = Array.from(document.getElementById('pivot-columns').selectedOptions).map(o => o.value);
        const values = Array.from(document.getElementById('pivot-values').selectedOptions).map(o => o.value);
        
        if (index.length === 0) {
            showToast('请选择行索引', 'warning');
            return;
        }
        if (columns.length === 0) {
            showToast('请选择列字段', 'warning');
            return;
        }
        if (values.length === 0) {
            showToast('请选择值字段', 'warning');
            return;
        }
        
        const params = {
            index,
            columns,
            values,
            aggfunc: document.getElementById('pivot-aggfunc').value
        };
        
        executeOperation('生成透视表', () => api.pivotTable(params));
    });
    
    document.getElementById('btn-undo').addEventListener('click', async () => {
        try {
            const result = await api.undo();
            if (result.undone) {
                updateUI(result);
                showToast('已撤销操作', 'info');
            } else {
                showToast('没有可撤销的操作', 'warning');
            }
        } catch (error) {
            showToast(`撤销失败: ${error.message}`, 'error');
        }
    });
    
    document.getElementById('btn-redo').addEventListener('click', async () => {
        try {
            const result = await api.redo();
            updateUI(result);
            showToast('已重做操作', 'info');
        } catch (error) {
            showToast(`重做失败: ${error.message}`, 'error');
        }
    });
    
    document.getElementById('btn-reset').addEventListener('click', async () => {
        if (!confirm('确定要重置所有操作吗？这将恢复到原始数据。')) return;
        try {
            const result = await api.reset();
            updateUI(result);
            showToast('已重置到原始数据', 'info');
        } catch (error) {
            showToast(`重置失败: ${error.message}`, 'error');
        }
    });
    
    document.getElementById('btn-export-csv').addEventListener('click', () => {
        api.downloadFile('csv');
        showToast('正在导出 CSV...', 'info');
    });
    
    document.getElementById('btn-export-excel').addEventListener('click', () => {
        api.downloadFile('excel');
        showToast('正在导出 Excel...', 'info');
    });
    
    document.getElementById('btn-view-report').addEventListener('click', async () => {
        try {
            const result = await api.getReport('text');
            document.getElementById('report-content').textContent = result.report_text;
            document.getElementById('report-modal').style.display = 'flex';
        } catch (error) {
            showToast(`获取报告失败: ${error.message}`, 'error');
        }
    });
    
    document.getElementById('btn-download-report').addEventListener('click', () => {
        api.downloadReport();
        showToast('正在下载报告...', 'info');
    });
    
    document.getElementById('close-report').addEventListener('click', () => {
        document.getElementById('report-modal').style.display = 'none';
    });
    
    document.querySelectorAll('.modal').forEach(modal => {
        modal.addEventListener('click', (e) => {
            if (e.target === modal) {
                modal.style.display = 'none';
            }
        });
    });
    
    document.addEventListener('keydown', async (e) => {
        if (!state.sessionId) return;
        
        if ((e.ctrlKey || e.metaKey) && e.key === 'z' && !e.shiftKey) {
            e.preventDefault();
            if (state.canUndo) document.getElementById('btn-undo').click();
        }
        
        if ((e.ctrlKey || e.metaKey) && (e.key === 'y' || (e.key === 'z' && e.shiftKey))) {
            e.preventDefault();
            if (state.canRedo) document.getElementById('btn-redo').click();
        }
    });
}

document.addEventListener('DOMContentLoaded', setupEventListeners);
