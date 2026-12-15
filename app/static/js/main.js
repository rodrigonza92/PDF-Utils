// Main JavaScript for PDF Utils Web

// ==================================================================
// Navbar glassmorphism on scroll
// ==================================================================
(function() {
    const navbar = document.getElementById('mainNavbar');
    if (!navbar) return;

    let ticking = false;
    window.addEventListener('scroll', () => {
        if (!ticking) {
            window.requestAnimationFrame(() => {
                if (window.scrollY > 60) {
                    navbar.classList.add('navbar-glass');
                } else {
                    navbar.classList.remove('navbar-glass');
                }
                ticking = false;
            });
            ticking = true;
        }
    }, { passive: true });
})();

// Success modal functions
let successModal;

function initializeSuccessModal() {
    if (typeof bootstrap !== 'undefined' && typeof bootstrap.Modal !== 'undefined') {
        const successModalEl = getById('successModal');
        if (successModalEl) {
            successModal = new bootstrap.Modal(successModalEl);

            successModalEl.addEventListener('hidden.bs.modal', function () {
                window.location.href = '/';
            });

            const homeBtn = getById('successModalHomeBtn');
            if (homeBtn) {
                homeBtn.addEventListener('click', function() {
                    if (successModal) {
                        successModal.hide();
                    }
                    window.location.href = '/';
                });
            }
        }
    } else {
        setTimeout(initializeSuccessModal, 100);
    }
}

function showSuccessModal(options = {}) {
    const {
        title = '¡Éxito!',
        message = 'Operación completada correctamente.',
        downloadUrl = null,
        downloadFilename = 'archivo'
    } = options;

    safeSet('successModalTitle', 'textContent', title);
    safeSet('successModalMessage', 'innerHTML', `
        <i class="ti ti-circle-check"></i>
        <span>${message}</span>
    `);

    const downloadBtn = getById('successModalDownloadBtn');
    if (downloadBtn && downloadUrl) {
        downloadBtn.href = downloadUrl;
        downloadBtn.download = downloadFilename;
        downloadBtn.classList.remove('d-none');
    } else if (downloadBtn) {
        downloadBtn.classList.add('d-none');
    }

    if (successModal) {
        successModal.show();
    }
}

// Utility functions
function showProgress(message) {
    const progressEl = getById('progress');
    if (progressEl) {
        progressEl.classList.remove('d-none');
    }
    const progressTextEl = getById('progressText');
    if (progressTextEl) {
        progressTextEl.textContent = message;
    }
}

function hideProgress() {
    const progressEl = getById('progress');
    if (progressEl) {
        progressEl.classList.add('d-none');
    }
}

function showResult() {
    // Deprecated: no longer used with modal implementation
    const resultEl = getById('result');
    if (resultEl) {
        resultEl.classList.remove('d-none');
    }
}

function hideResult() {
    // Deprecated: no longer used with modal implementation
    const resultEl = getById('result');
    if (resultEl) {
        resultEl.classList.add('d-none');
    }
}

function getById(id) {
    return document.getElementById(id);
}

function addEventById(id, event, callback) {
    const el = getById(id);
    if (el) {
        el.addEventListener(event, callback);
    }
    return el;
}

function safeSet(id, prop, value) {
    const el = getById(id);
    if (el) {
        el[prop] = value;
    }
}

function safeAddEventListener(el, event, callback) {
    if (el) {
        el.addEventListener(event, callback);
    }
}

function showError(message) {
    const errorEl = getById('error');
    if (errorEl) {
        errorEl.classList.remove('d-none');
    }
    const errorMessageEl = getById('errorMessage');
    if (errorMessageEl) {
        errorMessageEl.textContent = message;
    }
}

function hideError() {
    const errorEl = getById('error');
    if (errorEl) {
        errorEl.classList.add('d-none');
    }
}

function resetForm() {
    hideProgress();
    hideError();
    
    // Reset file inputs
    const fileInput = getById('pdfFile') || getById('pdfFiles') || getById('imageFiles') || getById('wordFile') || getById('powerpointFile') || getById('excelFile');
    if (fileInput) {
        fileInput.value = '';
    }
    
    // Reset file list
    const fileList = getById('selectedFilesList');
    if (fileList) {
        fileList.replaceChildren();
        fileList.parentElement.classList.add('d-none');
    }
    
    // Reset buttons
    const submitBtn = getById('submitBtn');
    if (submitBtn) {
        submitBtn.disabled = true;
    }
}

function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    if (i < 0) i = 0;
    const size = (bytes / Math.pow(k, i)).toFixed(2);
    return size + ' ' + sizes[i];
}

// Compress page
if (getById('compressForm')) {
    const compressForm = getById('compressForm');
    const dropZone = getById('dropZone');
    const fileInput = getById('pdfFile');
    let selectedFile = null;

    if (fileInput) if (fileInput) fileInput.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) {
            selectedFile = file;
            showFileInfo(file);
            getById('submitBtn').disabled = false;
        }
    });

    if (dropZone) dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.add('dragover');
    });

    if (dropZone) dropZone.addEventListener('dragleave', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');
    });

    if (dropZone) dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');

        const file = e.dataTransfer.files[0];
        if (file && (file.type === 'application/pdf' || file.name.endsWith('.pdf'))) {
            selectedFile = file;
            showFileInfo(file);
            getById('submitBtn').disabled = false;
        } else {
            showError('Por favor arrastra solo archivos PDF');
        }
    });

    function showFileInfo(file) {
        getById('fileInfo').classList.remove('d-none');
        getById('fileName').textContent = file.name;
        getById('fileSize').textContent = formatFileSize(file.size);
    }

    if (compressForm) compressForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        if (!selectedFile) {
            showError('Por favor selecciona un archivo PDF');
            return;
        }

        const quality = getById('quality').value;

        showProgress('Comprimiendo PDF...');
        hideError();

        const formData = new FormData();
        formData.append('file', selectedFile);
        formData.append('quality', quality);

        try {
            const response = await fetch('/compress/', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Error en la compresión');
            }

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const filename = response.headers.get('X-Filename') || 'compressed.pdf';

            hideProgress();
            showSuccessModal({
                title: '¡Éxito!',
                message: 'PDF comprimido correctamente.',
                downloadUrl: url,
                downloadFilename: filename
            });

        } catch (error) {
            hideProgress();
            showError(error.message);
        }
    });

    getById('resetBtn').addEventListener('click', () => {
        selectedFile = null;
        resetForm();
    });
}

// Unlock page
if (getById('unlockForm')) {
    const unlockForm = getById('unlockForm');
    const dropZone = getById('dropZone');
    const fileInput = getById('pdfFile');
    let selectedFile = null;

    if (fileInput) fileInput.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) {
            selectedFile = file;
            showFileInfo(file);
            getById('submitBtn').disabled = false;
        }
    });

    if (dropZone) dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.add('dragover');
    });

    if (dropZone) dropZone.addEventListener('dragleave', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');
    });

    if (dropZone) dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');

        const file = e.dataTransfer.files[0];
        if (file && (file.type === 'application/pdf' || file.name.endsWith('.pdf'))) {
            selectedFile = file;
            showFileInfo(file);
            getById('submitBtn').disabled = false;
        } else {
            showError('Por favor arrastra solo archivos PDF');
        }
    });

    function showFileInfo(file) {
        getById('fileInfo').classList.remove('d-none');
        getById('fileName').textContent = file.name;
        getById('fileSize').textContent = formatFileSize(file.size);
    }

    if (unlockForm) unlockForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        if (!selectedFile) {
            showError('Por favor selecciona un archivo PDF');
            return;
        }

        showProgress('Desbloqueando PDF...');
        hideError();

        const formData = new FormData();
        formData.append('file', selectedFile);

        const unlockPassword = getById('pdfPassword');
        if (unlockPassword && unlockPassword.value) {
            formData.append('password', unlockPassword.value);
        }

        try {
            const response = await fetch('/unlock/', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Error al desbloquear');
            }

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const filename = response.headers.get('X-Filename') || 'unlocked.pdf';

            hideProgress();
            showSuccessModal({
                title: '¡Éxito!',
                message: 'PDF desbloqueado correctamente.',
                downloadUrl: url,
                downloadFilename: filename
            });

        } catch (error) {
            hideProgress();
            showError(error.message);
        }
    });

    getById('resetBtn').addEventListener('click', () => {
        selectedFile = null;
        resetForm();
    });
}

// Merge page
if (getById('mergeForm')) {
    const mergeForm = getById('mergeForm');
    const dropZone = getById('dropZone');
    const fileInput = getById('pdfFiles');
    let mergeFiles = [];

    if (fileInput) fileInput.addEventListener('change', (e) => {
        const files = Array.from(e.target.files);
        mergeFiles = files;
        updateFileList(files);
    });

    if (dropZone) dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.add('dragover');
    });

    if (dropZone) dropZone.addEventListener('dragleave', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');
    });

    if (dropZone) dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');

        const files = Array.from(e.dataTransfer.files);
        const pdfFiles = files.filter(file => file.type === 'application/pdf' || file.name.endsWith('.pdf'));

        if (pdfFiles.length === 0) {
            showError('Por favor arrastra solo archivos PDF');
            return;
        }

        mergeFiles = [...mergeFiles, ...pdfFiles];
        updateFileList(mergeFiles);
    });

    function moverArchivo(desde, hacia) {
        if (hacia < 0 || hacia >= mergeFiles.length) return;
        const [movido] = mergeFiles.splice(desde, 1);
        mergeFiles.splice(hacia, 0, movido);
        updateFileList(mergeFiles);
    }

    function updateFileList(files) {
        const fileList = getById('selectedFilesList');
        const fileListContainer = getById('fileList');
        fileList.replaceChildren();

        if (files.length > 0) {
            fileListContainer.classList.remove('d-none');
        } else {
            fileListContainer.classList.add('d-none');
        }

        files.forEach((file, index) => {
            const li = document.createElement('li');
            li.className = 'list-group-item merge-file-row';
            li.draggable = true;
            li.dataset.index = String(index);
            const primero = index === 0;
            const ultimo = index === files.length - 1;
            li.innerHTML = `
                <span class="merge-order-badge">${index + 1}</span>
                <i class="ti ti-grip-vertical text-muted merge-drag-handle" title="Arrastrar para cambiar el orden"></i>
                <i class="ti ti-file text-primary"></i>
                <span class="merge-file-name">${file.name}</span>
                <span class="badge bg-secondary rounded-pill ms-2">${formatFileSize(file.size)}</span>
                <span class="merge-file-actions">
                    <button type="button" class="btn btn-sm btn-outline-secondary move-file-btn" data-index="${index}" data-dir="-1" ${primero ? 'disabled' : ''} title="Subir">
                        <i class="ti ti-arrow-up"></i>
                    </button>
                    <button type="button" class="btn btn-sm btn-outline-secondary move-file-btn" data-index="${index}" data-dir="1" ${ultimo ? 'disabled' : ''} title="Bajar">
                        <i class="ti ti-arrow-down"></i>
                    </button>
                    <button type="button" class="btn btn-sm btn-outline-danger remove-file-btn" data-index="${index}" title="Quitar">
                        <i class="ti ti-x"></i>
                    </button>
                </span>
            `;
            fileList.appendChild(li);
        });

        const submitBtn = getById('submitBtn');
        submitBtn.disabled = files.length < 2;
    }

    const fileList = getById('selectedFilesList');
    if (fileList) {
        fileList.addEventListener('click', (e) => {
            const mover = e.target.closest('.move-file-btn');
            if (mover && !mover.disabled) {
                const desde = parseInt(mover.dataset.index);
                moverArchivo(desde, desde + parseInt(mover.dataset.dir));
                return;
            }
            const removeBtn = e.target.closest('.remove-file-btn');
            if (removeBtn) {
                mergeFiles.splice(parseInt(removeBtn.dataset.index), 1);
                updateFileList(mergeFiles);
            }
        });

        // Arrastrar y soltar: cómodo con mouse, las flechas cubren el celular.
        let arrastrando = null;
        fileList.addEventListener('dragstart', (e) => {
            const fila = e.target.closest('li');
            if (!fila) return;
            arrastrando = parseInt(fila.dataset.index);
            fila.classList.add('dragging');
            e.dataTransfer.effectAllowed = 'move';
            try { e.dataTransfer.setData('text/plain', String(arrastrando)); } catch (err) { /* Safari exige setData */ }
        });
        fileList.addEventListener('dragend', () => {
            fileList.querySelectorAll('.dragging, .drop-target')
                .forEach((el) => el.classList.remove('dragging', 'drop-target'));
            arrastrando = null;
        });
        fileList.addEventListener('dragover', (e) => {
            const fila = e.target.closest('li');
            if (!fila || arrastrando === null) return;
            e.preventDefault();
            e.dataTransfer.dropEffect = 'move';
            fileList.querySelectorAll('.drop-target').forEach((el) => el.classList.remove('drop-target'));
            if (fila.dataset.index !== String(arrastrando)) fila.classList.add('drop-target');
        });
        fileList.addEventListener('drop', (e) => {
            const fila = e.target.closest('li');
            if (!fila || arrastrando === null) return;
            e.preventDefault();
            const destino = parseInt(fila.dataset.index);
            if (destino !== arrastrando) moverArchivo(arrastrando, destino);
            arrastrando = null;
        });
    }

    if (mergeForm) mergeForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        if (mergeFiles.length < 2) {
            showError('Por favor selecciona al menos 2 archivos PDF');
            return;
        }

        const mergeMethod = document.querySelector('input[name="mergeMethod"]:checked')?.value || 'pypdf2';

        showProgress('Uniendo PDFs...');
        hideError();

        const formData = new FormData();
        mergeFiles.forEach(file => {
            formData.append('files', file);
        });

        const endpoint = mergeMethod === 'pikepdf' ? '/merge-pikepdf/' : '/merge/';

        try {
            const response = await fetch(endpoint, {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Error al unir PDFs');
            }

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);

            hideProgress();
            showSuccessModal({
                title: '¡Éxito!',
                message: 'PDFs unidos correctamente.',
                downloadUrl: url,
                downloadFilename: 'merged.pdf'
            });

        } catch (error) {
            hideProgress();
            showError(error.message);
        }
    });

    getById('resetBtn').addEventListener('click', () => {
        mergeFiles = [];
        resetForm();
    });

    getById('retryBtn').addEventListener('click', () => {
        hideError();
    });
}

// Split single pages page
if (getById('splitSinglePagesForm')) {
    const splitSinglePagesForm = getById('splitSinglePagesForm');
    const dropZone = getById('dropZone');
    const fileInput = getById('pdfFile');
    let selectedFile = null;
    
    // File input change
    if (fileInput) fileInput.addEventListener('change', function() {
        const file = this.files[0];
        if (file) {
            selectedFile = file;
            getById('fileName').textContent = file.name;
            getById('fileSize').textContent = formatFileSize(file.size);
            getById('fileInfo').classList.remove('d-none');
            getById('submitBtn').disabled = false;
        }
    });
    
    // Drag and drop
    if (dropZone) dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.add('border-primary', 'bg-light');
    });
    
    if (dropZone) dropZone.addEventListener('dragleave', () => {
        dropZone.classList.remove('border-primary', 'bg-light');
    });
    
    if (dropZone) dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('border-primary', 'bg-light');
        
        const file = e.dataTransfer.files[0];
        if (file && file.type === 'application/pdf') {
            selectedFile = file;
            getById('fileName').textContent = file.name;
            getById('fileSize').textContent = formatFileSize(file.size);
            getById('fileInfo').classList.remove('d-none');
            getById('submitBtn').disabled = false;
        }
    });
    
    if (splitSinglePagesForm) splitSinglePagesForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        if (!selectedFile) {
            showError('Por favor selecciona un archivo PDF');
            return;
        }
        
        showProgress('Separando páginas...');
        hideError();
        
        const formData = new FormData();
        formData.append('file', selectedFile);
        
        try {
            const response = await fetch('/split-single-pages/', {
                method: 'POST',
                body: formData
            });
            
            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Error al separar páginas');
            }
            
            // Get blob from response
            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const pageCount = response.headers.get('X-File-Count');
            
            hideProgress();
            showSuccessModal({
                title: 'Páginas separadas',
                message: `Se separaron ${pageCount} páginas individuales.`,
                downloadUrl: url,
                downloadFilename: 'split_pages.zip'
            });
            
        } catch (error) {
            hideProgress();
            showError(error.message);
        }
    });
    
    const resetBtn = getById('resetBtn');
    if (resetBtn) resetBtn.addEventListener('click', () => {
        selectedFile = null;
        resetForm();
    });
    
    const retryBtn = getById('retryBtn');
    if (retryBtn) retryBtn.addEventListener('click', () => {
        hideError();
    });
}


// Images to PDF page
if (getById('imagesForm')) {
    const imagesForm = getById('imagesForm');
    const dropZone = getById('dropZone');
    const fileInput = getById('imageFiles');
    let imageFiles = [];

    if (fileInput) fileInput.addEventListener('change', (e) => {
        const files = Array.from(e.target.files);
        imageFiles = files;
        updateImageFileList(files);
    });

    if (dropZone) dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.add('dragover');
    });

    if (dropZone) dropZone.addEventListener('dragleave', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');
    });

    if (dropZone) dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');

        const files = Array.from(e.dataTransfer.files);
        const validTypes = ['image/jpeg', 'image/png', 'image/bmp', 'image/tiff', 'image/gif', 'image/webp'];
        const validExtensions = ['.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.gif', '.webp'];
        const imageFilesDropped = files.filter(file => {
            return validTypes.includes(file.type) || validExtensions.some(ext => file.name.toLowerCase().endsWith(ext));
        });

        if (imageFilesDropped.length === 0) {
            showError('Por favor arrastra solo archivos de imagen');
            return;
        }

        imageFiles = [...imageFiles, ...imageFilesDropped];
        updateImageFileList(imageFiles);
    });

    function updateImageFileList(files) {
        const fileList = getById('selectedFilesList');
        const fileListContainer = getById('fileList');
        fileList.replaceChildren();

        if (files.length > 0) {
            fileListContainer.classList.remove('d-none');
        } else {
            fileListContainer.classList.add('d-none');
        }

        files.forEach((file, index) => {
            const li = document.createElement('li');
            li.className = 'list-group-item';
            li.innerHTML = `
                <i class="ti ti-photo text-warning"></i>
                ${file.name}
                <span class="badge bg-secondary rounded-pill ms-2">${formatFileSize(file.size)}</span>
                <button type="button" class="btn btn-sm btn-outline-danger float-end remove-image-btn" data-index="${index}">
                    <i class="ti ti-x"></i>
                </button>
            `;
            fileList.appendChild(li);
        });

        const submitBtn = getById('submitBtn');
        submitBtn.disabled = files.length < 1;
    }

    fileList = getById('selectedFilesList');
    if (fileList) fileList.addEventListener('click', (e) => {
        const removeBtn = e.target.closest('.remove-image-btn');
        if (removeBtn) {
            const index = parseInt(removeBtn.dataset.index);
            imageFiles.splice(index, 1);
            updateImageFileList(imageFiles);
        }
    });

    if (imagesForm) imagesForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        if (imageFiles.length < 1) {
            showError('Por favor selecciona al menos 1 imagen');
            return;
        }

        showProgress('Convirtiendo imágenes a PDF...');
        hideError();

        const formData = new FormData();
        imageFiles.forEach(file => {
            formData.append('files', file);
        });

        try {
            const response = await fetch('/images/', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Error al convertir imágenes');
            }

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);

            hideProgress();
            showSuccessModal({
                title: '¡Éxito!',
                message: 'Imágenes convertidas a PDF correctamente.',
                downloadUrl: url,
                downloadFilename: 'images_converted.pdf'
            });

        } catch (error) {
            hideProgress();
            showError(error.message);
        }
    });

    getById('resetBtn').addEventListener('click', () => {
        imageFiles = [];
        resetForm();
    });

    getById('retryBtn').addEventListener('click', () => {
        hideError();
    });
}

// Extract images page
if (getById('extractImagesForm')) {
    const extractImagesForm = getById('extractImagesForm');
    const dropZone = getById('dropZone');
    const fileInput = getById('pdfFile');
    let selectedFile = null;

    if (fileInput) fileInput.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) {
            selectedFile = file;
            showFileInfo(file);
            getById('submitBtn').disabled = false;
        }
    });

    if (dropZone) dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.add('dragover');
    });

    if (dropZone) dropZone.addEventListener('dragleave', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');
    });

    if (dropZone) dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');

        const file = e.dataTransfer.files[0];
        if (file && file.type === 'application/pdf') {
            selectedFile = file;
            showFileInfo(file);
            getById('submitBtn').disabled = false;
        } else {
            showError('Por favor arrastra solo archivos PDF');
        }
    });

    function showFileInfo(file) {
        getById('fileInfo').classList.remove('d-none');
        getById('fileName').textContent = file.name;
        getById('fileSize').textContent = formatFileSize(file.size);
    }

    if (extractImagesForm) extractImagesForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        if (!selectedFile) {
            showError('Por favor selecciona un archivo PDF');
            return;
        }

        showProgress('Extrayendo imágenes...');
        hideError();

        const formData = new FormData();
        formData.append('file', selectedFile);

        try {
            const response = await fetch('/extract-images/', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Error al extraer imágenes');
            }

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const imageCount = response.headers.get('X-Image-Count');

            hideProgress();
            showSuccessModal({
                title: '¡Éxito!',
                message: `Imágenes extraídas correctamente. (${imageCount} imágenes)`,
                downloadUrl: url,
                downloadFilename: 'extracted_images.zip'
            });

        } catch (error) {
            hideProgress();
            showError(error.message);
        }
    });

    getById('resetBtn').addEventListener('click', () => {
        selectedFile = null;
        resetForm();
    });

    getById('retryBtn').addEventListener('click', () => {
        hideError();
    });
}

// Rotate page
if (getById('rotateForm')) {
    const rotateForm = getById('rotateForm');
    const dropZone = getById('dropZone');
    const fileInput = getById('pdfFile');
    const rotationSelect = getById('rotation');
    const pageModeSelect = getById('pageMode');
    let selectedFile = null;

    if (fileInput) fileInput.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) {
            selectedFile = file;
            showFileInfo(file);
            getById('submitBtn').disabled = false;
        }
    });

    if (dropZone) dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.add('dragover');
    });

    if (dropZone) dropZone.addEventListener('dragleave', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');
    });

    if (dropZone) dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');

        const file = e.dataTransfer.files[0];
        if (file && file.type === 'application/pdf') {
            selectedFile = file;
            showFileInfo(file);
            getById('submitBtn').disabled = false;
        } else {
            showError('Por favor arrastra solo archivos PDF');
        }
    });

    function showFileInfo(file) {
        getById('fileInfo').classList.remove('d-none');
        getById('fileName').textContent = file.name;
        getById('fileSize').textContent = formatFileSize(file.size);
    }

    if (rotateForm) rotateForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        if (!selectedFile) {
            showError('Por favor selecciona un archivo PDF');
            return;
        }

        showProgress('Rotando PDF...');
        hideError();

        const formData = new FormData();
        formData.append('file', selectedFile);
        formData.append('rotation', rotationSelect.value);
        formData.append('page_number', pageModeSelect.value);

        try {
            const response = await fetch('/rotate/', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Error al rotar PDF');
            }

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const rotation = response.headers.get('X-Rotation');

            hideProgress();
            showSuccessModal({
                title: '¡Éxito!',
                message: `PDF rotado correctamente. (${rotation}°)`,
                downloadUrl: url,
                downloadFilename: 'rotated.pdf'
            });

        } catch (error) {
            hideProgress();
            showError(error.message);
        }
    });

    getById('resetBtn').addEventListener('click', () => {
        selectedFile = null;
        resetForm();
    });

    getById('retryBtn').addEventListener('click', () => {
        hideError();
    });
}

// Attach file page
if (getById('attachForm')) {
    const attachForm = getById('attachForm');
    const dropZoneMain = getById('dropZoneMain');
    const dropZoneAttach = getById('dropZoneAttach');
    const mainFileInput = getById('mainFile');
    const attachFileInput = getById('attachFile');
    let selectedMainFile = null;
    let selectedAttachFile = null;

    mainFileInput.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) {
            selectedMainFile = file;
            showMainFileInfo(file);
            checkSubmitButton();
        }
    });

    attachFileInput.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) {
            selectedAttachFile = file;
            showAttachFileInfo(file);
            checkSubmitButton();
        }
    });

    dropZoneMain.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZoneMain.classList.add('dragover');
    });

    dropZoneMain.addEventListener('dragleave', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZoneMain.classList.remove('dragover');
    });

    dropZoneMain.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZoneMain.classList.remove('dragover');

        const file = e.dataTransfer.files[0];
        if (file && file.type === 'application/pdf') {
            selectedMainFile = file;
            showMainFileInfo(file);
            checkSubmitButton();
        } else {
            showError('Por favor arrastra solo archivos PDF');
        }
    });

    dropZoneAttach.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZoneAttach.classList.add('dragover');
    });

    dropZoneAttach.addEventListener('dragleave', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZoneAttach.classList.remove('dragover');
    });

    dropZoneAttach.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZoneAttach.classList.remove('dragover');

        const file = e.dataTransfer.files[0];
        if (file) {
            selectedAttachFile = file;
            showAttachFileInfo(file);
            checkSubmitButton();
        }
    });

    function showMainFileInfo(file) {
        getById('mainFileInfo').classList.remove('d-none');
        getById('mainFileName').textContent = file.name;
        getById('mainFileSize').textContent = formatFileSize(file.size);
    }

    function showAttachFileInfo(file) {
        getById('attachFileInfo').classList.remove('d-none');
        getById('attachFileName').textContent = file.name;
        getById('attachFileSize').textContent = formatFileSize(file.size);
    }

    function checkSubmitButton() {
        const submitBtn = getById('submitBtn');
        submitBtn.disabled = !selectedMainFile || !selectedAttachFile;
    }

    if (attachForm) attachForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        if (!selectedMainFile || !selectedAttachFile) {
            showError('Por favor selecciona ambos archivos');
            return;
        }

        showProgress('Adjuntando archivo...');
        hideError();

        const formData = new FormData();
        formData.append('main_file', selectedMainFile);
        formData.append('attachment_file', selectedAttachFile);
        formData.append('page_number', getById('pageNumber').value);
        formData.append('x_position', getById('xPosition').value);
        formData.append('y_position', getById('yPosition').value);

        try {
            const response = await fetch('/attach/', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Error al adjuntar archivo');
            }

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const attachmentName = response.headers.get('X-Attachment-Name');

            hideProgress();
            showSuccessModal({
                title: '¡Éxito!',
                message: `Archivo adjuntado correctamente. (${attachmentName})`,
                downloadUrl: url,
                downloadFilename: 'with_attachment.pdf'
            });

        } catch (error) {
            hideProgress();
            showError(error.message);
        }
    });

    getById('resetBtn').addEventListener('click', () => {
        selectedMainFile = null;
        selectedAttachFile = null;
        resetForm();
    });

    getById('retryBtn').addEventListener('click', () => {
        hideError();
    });
}

// Delete pages page
if (getById('deletePagesForm')) {
    const deletePagesForm = getById('deletePagesForm');
    const dropZone = getById('dropZone');
    const fileInput = getById('pdfFile');
    const deleteModeSelect = getById('deleteMode');
    const singleMode = getById('singleMode');
    const rangeMode = getById('rangeMode');
    const multipleMode = getById('multipleMode');
    let selectedFile = null;

    if (fileInput) fileInput.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) {
            selectedFile = file;
            showFileInfo(file);
            getById('submitBtn').disabled = false;
        }
    });

    if (dropZone) dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.add('dragover');
    });

    if (dropZone) dropZone.addEventListener('dragleave', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');
    });

    if (dropZone) dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');

        const file = e.dataTransfer.files[0];
        if (file && file.type === 'application/pdf') {
            selectedFile = file;
            showFileInfo(file);
            getById('submitBtn').disabled = false;
        } else {
            showError('Por favor arrastra solo archivos PDF');
        }
    });

    function showFileInfo(file) {
        getById('fileInfo').classList.remove('d-none');
        getById('fileName').textContent = file.name;
        getById('fileSize').textContent = formatFileSize(file.size);
    }

    deleteModeSelect.addEventListener('change', (e) => {
        const mode = e.target.value;
        singleMode.classList.add('d-none');
        rangeMode.classList.add('d-none');
        multipleMode.classList.add('d-none');

        if (mode === 'single') {
            singleMode.classList.remove('d-none');
        } else if (mode === 'range') {
            rangeMode.classList.remove('d-none');
        } else if (mode === 'multiple') {
            multipleMode.classList.remove('d-none');
        }
    });

    if (deletePagesForm) deletePagesForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        if (!selectedFile) {
            showError('Por favor selecciona un archivo PDF');
            return;
        }

        const mode = deleteModeSelect.value;
        if (mode === 'single') {
            const pageNum = getById('singlePageNumber').value;
            if (!pageNum) {
                showError('Por favor ingresa un número de página');
                hideProgress();
                return;
            }
        } else if (mode === 'range') {
            const from = getById('fromPage').value;
            const to = getById('toPage').value;
            if (!from || !to) {
                showError('Por favor ingresa el rango de páginas (desde y hasta)');
                hideProgress();
                return;
            }
        } else if (mode === 'multiple') {
            const pages = getById('multiplePages').value;
            if (!pages) {
                showError('Por favor ingresa los números de página');
                hideProgress();
                return;
            }
        }

        const formData = new FormData();
        formData.append('file', selectedFile);
        formData.append('mode', mode);

        if (mode === 'single') {
            formData.append('page_number', getById('singlePageNumber').value);
        } else if (mode === 'range') {
            formData.append('from_page', getById('fromPage').value);
            formData.append('to_page', getById('toPage').value);
        } else if (mode === 'multiple') {
            formData.append('pages', getById('multiplePages').value);
        }

        try {
            const response = await fetch('/delete-pages/', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Error al eliminar páginas');
            }

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);

            hideProgress();
            showSuccessModal({
                title: '¡Éxito!',
                message: 'Páginas eliminadas correctamente.',
                downloadUrl: url,
                downloadFilename: 'deleted_pages.pdf'
            });

        } catch (error) {
            hideProgress();
            showError(error.message);
        }
    });

    getById('resetBtn').addEventListener('click', () => {
        selectedFile = null;
        resetForm();
    });

    getById('retryBtn').addEventListener('click', () => {
        hideError();
    });
}

// Split pages page
if (getById('splitPagesForm')) {
    const splitPagesForm = getById('splitPagesForm');
    const dropZone = getById('dropZone');
    const fileInput = getById('pdfFile');
    const rowsSelect = getById('rows');
    const columnsSelect = getById('columns');
    const gridPreview = getById('gridPreview');
    const totalParts = getById('totalParts');
    let selectedFile = null;

    if (fileInput) fileInput.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) {
            selectedFile = file;
            showFileInfo(file);
            getById('submitBtn').disabled = false;
        }
    });

    if (dropZone) dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.add('dragover');
    });

    if (dropZone) dropZone.addEventListener('dragleave', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');
    });

    if (dropZone) dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');

        const file = e.dataTransfer.files[0];
        if (file && file.type === 'application/pdf') {
            selectedFile = file;
            showFileInfo(file);
            getById('submitBtn').disabled = false;
        } else {
            showError('Por favor arrastra solo archivos PDF');
        }
    });

    function showFileInfo(file) {
        getById('fileInfo').classList.remove('d-none');
        getById('fileName').textContent = file.name;
        getById('fileSize').textContent = formatFileSize(file.size);
    }

    function updateGridPreview() {
        const rows = parseInt(rowsSelect.value);
        const columns = parseInt(columnsSelect.value);
        const total = rows * columns;

        gridPreview.textContent = rows + 'x' + columns;
        totalParts.textContent = total;
    }

    rowsSelect.addEventListener('change', updateGridPreview);
    columnsSelect.addEventListener('change', updateGridPreview);

    if (splitPagesForm) splitPagesForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        if (!selectedFile) {
            showError('Por favor selecciona un archivo PDF');
            return;
        }

        showProgress('Dividiendo páginas...');
        hideError();

        const formData = new FormData();
        formData.append('file', selectedFile);
        formData.append('rows', rowsSelect.value);
        formData.append('columns', columnsSelect.value);

        try {
            const response = await fetch('/split-pages/', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Error al dividir páginas');
            }

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);

            hideProgress();
            showSuccessModal({
                title: '¡Éxito!',
                message: 'Páginas divididas en cuadrícula correctamente.',
                downloadUrl: url,
                downloadFilename: 'split.pdf'
            });

        } catch (error) {
            hideProgress();
            showError(error.message);
        }
    });

    getById('resetBtn').addEventListener('click', () => {
        selectedFile = null;
        resetForm();
    });

    getById('retryBtn').addEventListener('click', () => {
        hideError();
    });
}

// PDF to Word page
if (getById('pdfToWordForm')) {
    const pdfToWordForm = getById('pdfToWordForm');
    const dropZone = getById('dropZone');
    const fileInput = getById('pdfFile');
    let selectedFile = null;

    if (fileInput) fileInput.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) {
            selectedFile = file;
            showFileInfo(file);
            getById('submitBtn').disabled = false;
        }
    });

    if (dropZone) dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.add('dragover');
    });

    if (dropZone) dropZone.addEventListener('dragleave', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');
    });

    if (dropZone) dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');

        const file = e.dataTransfer.files[0];
        if (file && (file.type === 'application/pdf' || file.name.endsWith('.pdf'))) {
            selectedFile = file;
            showFileInfo(file);
            getById('submitBtn').disabled = false;
        } else {
            showError('Por favor arrastra solo archivos PDF');
        }
    });

    function showFileInfo(file) {
        getById('fileInfo').classList.remove('d-none');
        getById('fileName').textContent = file.name;
        getById('fileSize').textContent = formatFileSize(file.size);
    }

    if (pdfToWordForm) pdfToWordForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        if (!selectedFile) {
            showError('Por favor selecciona un archivo PDF');
            return;
        }

        const format = getById('format').value;
        const mode = getById('mode').value;

        showProgress('Convirtiendo PDF a Word...');
        hideError();

        const formData = new FormData();
        formData.append('file', selectedFile);
        formData.append('format', format);
        formData.append('mode', mode);

        try {
            const response = await fetch('/pdf-to-word/', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Error en la conversión');
            }

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const filename = response.headers.get('X-Filename') || selectedFile.name.replace('.pdf', '.' + format);

            hideProgress();
            showSuccessModal({
                title: '¡Éxito!',
                message: 'PDF convertido a Word correctamente.',
                downloadUrl: url,
                downloadFilename: filename
            });

        } catch (error) {
            hideProgress();
            showError(error.message);
        }
    });

    getById('resetBtn').addEventListener('click', () => {
        selectedFile = null;
        resetForm();
    });
}

// PDF to Excel page
if (getById('pdfToExcelForm')) {
    const pdfToExcelForm = getById('pdfToExcelForm');
    const dropZone = getById('dropZone');
    const fileInput = getById('pdfFile');
    let selectedFile = null;

    if (fileInput) fileInput.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) {
            selectedFile = file;
            showFileInfo(file);
            getById('submitBtn').disabled = false;
        }
    });

    if (dropZone) dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.add('dragover');
    });

    if (dropZone) dropZone.addEventListener('dragleave', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');
    });

    if (dropZone) dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');

        const file = e.dataTransfer.files[0];
        if (file && (file.type === 'application/pdf' || file.name.endsWith('.pdf'))) {
            selectedFile = file;
            showFileInfo(file);
            getById('submitBtn').disabled = false;
        } else {
            showError('Por favor arrastra solo archivos PDF');
        }
    });

    function showFileInfo(file) {
        getById('fileInfo').classList.remove('d-none');
        getById('fileName').textContent = file.name;
        getById('fileSize').textContent = formatFileSize(file.size);
    }

    if (pdfToExcelForm) pdfToExcelForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        if (!selectedFile) {
            showError('Por favor selecciona un archivo PDF');
            return;
        }

        const format = getById('format').value;
        const insertBlankColumn = getById('insertBlankColumn')?.checked || false;
        const minimizeWorksheets = getById('minimizeWorksheets')?.checked || false;

        showProgress('Convirtiendo PDF a Excel...');
        hideError();

        const formData = new FormData();
        formData.append('file', selectedFile);
        formData.append('format', format);
        formData.append('insert_blank_column', insertBlankColumn);
        formData.append('minimize_worksheets', minimizeWorksheets);

        try {
            const response = await fetch('/pdf-to-excel/', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Error en la conversión');
            }

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const filename = response.headers.get('X-Filename') || selectedFile.name.replace('.pdf', '.' + format);

            hideProgress();
            showSuccessModal({
                title: '¡Éxito!',
                message: 'PDF convertido a Excel correctamente.',
                downloadUrl: url,
                downloadFilename: filename
            });

        } catch (error) {
            hideProgress();
            showError(error.message);
        }
    });

    getById('resetBtn').addEventListener('click', () => {
        selectedFile = null;
        resetForm();
    });
}

// PDF to PowerPoint page
if (getById('pdfToPowerPointForm')) {
    const pdfToPowerPointForm = getById('pdfToPowerPointForm');
    const dropZone = getById('dropZone');
    const fileInput = getById('pdfFile');
    let selectedFile = null;

    if (fileInput) fileInput.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) {
            selectedFile = file;
            showFileInfo(file);
            getById('submitBtn').disabled = false;
        }
    });

    if (dropZone) dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.add('dragover');
    });

    if (dropZone) dropZone.addEventListener('dragleave', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');
    });

    if (dropZone) dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');

        const file = e.dataTransfer.files[0];
        if (file && (file.type === 'application/pdf' || file.name.endsWith('.pdf'))) {
            selectedFile = file;
            showFileInfo(file);
            getById('submitBtn').disabled = false;
        } else {
            showError('Por favor arrastra solo archivos PDF');
        }
    });

    function showFileInfo(file) {
        getById('fileInfo').classList.remove('d-none');
        getById('fileName').textContent = file.name;
        getById('fileSize').textContent = formatFileSize(file.size);
    }

    if (pdfToPowerPointForm) pdfToPowerPointForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        if (!selectedFile) {
            showError('Por favor selecciona un archivo PDF');
            return;
        }

        const format = getById('format').value;
        const slidesAsImages = getById('slidesAsImages')?.checked || false;

        showProgress('Convirtiendo PDF a PowerPoint...');
        hideError();

        const formData = new FormData();
        formData.append('file', selectedFile);
        formData.append('format', format);
        formData.append('slides_as_images', slidesAsImages);

        try {
            const response = await fetch('/pdf-to-powerpoint/', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Error en la conversión');
            }

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const filename = response.headers.get('X-Filename') || selectedFile.name.replace('.pdf', '.' + format);

            hideProgress();
            showSuccessModal({
                title: '¡Éxito!',
                message: 'PDF convertido a PowerPoint correctamente.',
                downloadUrl: url,
                downloadFilename: filename
            });

        } catch (error) {
            hideProgress();
            showError(error.message);
        }
    });

    getById('resetBtn').addEventListener('click', () => {
        selectedFile = null;
        resetForm();
    });
}

// HTML to PDF page
if (getById('htmlToPdfForm')) {
    const htmlToPdfForm = getById('htmlToPdfForm');
    const dropZone = getById('dropZone');
    const fileInput = getById('htmlFile');
    let selectedFile = null;

    if (fileInput) fileInput.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) {
            selectedFile = file;
            showFileInfo(file);
            getById('submitBtn').disabled = false;
        }
    });

    if (dropZone) dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.add('dragover');
    });

    if (dropZone) dropZone.addEventListener('dragleave', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');
    });

    if (dropZone) dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');

        const file = e.dataTransfer.files[0];
        const validExtensions = ['.html', '.htm'];
        if (file && validExtensions.some(ext => file.name.toLowerCase().endsWith(ext))) {
            selectedFile = file;
            showFileInfo(file);
            getById('submitBtn').disabled = false;
        } else {
            showError('Por favor arrastra solo archivos HTML');
        }
    });

    function showFileInfo(file) {
        getById('fileInfo').classList.remove('d-none');
        getById('fileName').textContent = file.name;
        getById('fileSize').textContent = formatFileSize(file.size);
    }

    if (htmlToPdfForm) htmlToPdfForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        if (!selectedFile) {
            showError('Por favor selecciona un archivo HTML');
            return;
        }

        const mediaType = getById('mediaType').value;
        const enableMediaQueries = getById('enableMediaQueries')?.checked || false;
        const fontEmbedding = getById('fontEmbedding').value;

        showProgress('Convirtiendo HTML a PDF...');
        hideError();

        const formData = new FormData();
        formData.append('file', selectedFile);
        formData.append('media_type', mediaType);
        formData.append('enable_media_queries', enableMediaQueries);
        formData.append('font_embedding', fontEmbedding);

        try {
            const response = await fetch('/html-to-pdf/', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Error en la conversión');
            }

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const filename = response.headers.get('X-Filename') || selectedFile.name.replace('.html', '.pdf');

            hideProgress();
            showSuccessModal({
                title: '¡Éxito!',
                message: 'HTML convertido a PDF correctamente.',
                downloadUrl: url,
                downloadFilename: filename
            });

        } catch (error) {
            hideProgress();
            showError(error.message);
        }
    });

    getById('resetBtn').addEventListener('click', () => {
        selectedFile = null;
        resetForm();
    });
}

// PDF to Text page
if (getById('pdfToTextForm')) {
    const pdfToTextForm = getById('pdfToTextForm');
    const dropZone = getById('dropZone');
    const fileInput = getById('pdfFile');
    let selectedFile = null;

    if (fileInput) fileInput.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) {
            selectedFile = file;
            showFileInfo(file);
            getById('submitBtn').disabled = false;
        }
    });

    if (dropZone) dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.add('dragover');
    });

    if (dropZone) dropZone.addEventListener('dragleave', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');
    });

    if (dropZone) dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');

        const file = e.dataTransfer.files[0];
        if (file && (file.type === 'application/pdf' || file.name.endsWith('.pdf'))) {
            selectedFile = file;
            showFileInfo(file);
            getById('submitBtn').disabled = false;
        } else {
            showError('Por favor arrastra solo archivos PDF');
        }
    });

    function showFileInfo(file) {
        getById('fileInfo').classList.remove('d-none');
        getById('fileName').textContent = file.name;
        getById('fileSize').textContent = formatFileSize(file.size);
    }

    if (pdfToTextForm) pdfToTextForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        if (!selectedFile) {
            showError('Por favor selecciona un archivo PDF');
            return;
        }

        showProgress('Extrayendo texto del PDF...');
        hideError();

        const formData = new FormData();
        formData.append('file', selectedFile);

        try {
            const response = await fetch('/pdf-to-text/', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Error en la conversión');
            }

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const filename = response.headers.get('X-Filename') || selectedFile.name.replace('.pdf', '.txt');

            hideProgress();
            showSuccessModal({
                title: '¡Éxito!',
                message: 'PDF convertido a texto correctamente.',
                downloadUrl: url,
                downloadFilename: filename
            });

        } catch (error) {
            hideProgress();
            showError(error.message);
        }
    });

    getById('resetBtn').addEventListener('click', () => {
        selectedFile = null;
        resetForm();
    });
}

// Protect page
if (getById('protectForm')) {
    const protectForm = getById('protectForm');
    const dropZone = getById('dropZone');
    const fileInput = getById('pdfFile');
    const clave = getById('protectPassword');
    let selectedFile = null;

    function mostrarArchivo(file) {
        selectedFile = file;
        getById('fileInfo').classList.remove('d-none');
        getById('fileName').textContent = file.name;
        getById('fileSize').textContent = formatFileSize(file.size);
        getById('submitBtn').disabled = false;
    }

    if (fileInput) fileInput.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) mostrarArchivo(file);
    });

    if (dropZone) dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.add('dragover');
    });

    if (dropZone) dropZone.addEventListener('dragleave', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');
    });

    if (dropZone) dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');

        const file = e.dataTransfer.files[0];
        if (file && (file.type === 'application/pdf' || file.name.endsWith('.pdf'))) {
            mostrarArchivo(file);
        } else {
            showError('Por favor arrastra solo archivos PDF');
        }
    });

    if (protectForm) protectForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        if (!selectedFile) {
            showError('Por favor selecciona un archivo PDF');
            return;
        }
        const password = clave ? clave.value : '';
        if (password.length < 4) {
            showError('La contraseña necesita al menos 4 caracteres');
            return;
        }

        showProgress('Protegiendo el PDF...');
        hideError();

        const formData = new FormData();
        formData.append('file', selectedFile);
        formData.append('password', password);

        try {
            const response = await fetch('/protect/', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'No se pudo proteger el PDF');
            }

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const filename = selectedFile.name.replace(/\.pdf$/i, '') + '_protegido.pdf';

            hideProgress();
            showSuccessModal({
                title: '¡Listo!',
                message: 'El PDF pide contraseña para abrirse. Guardala: sin ella no se puede recuperar.',
                downloadUrl: url,
                downloadFilename: filename
            });

        } catch (error) {
            hideProgress();
            showError(error.message);
        }
    });

    getById('resetBtn').addEventListener('click', () => {
        selectedFile = null;
        if (clave) clave.value = '';
        resetForm();
    });
}

// OCR page
if (getById('ocrForm')) {
    const ocrForm = getById('ocrForm');
    const dropZone = getById('dropZone');
    const fileInput = getById('pdfFile');
    const idioma = getById('ocrLanguage');
    let selectedFile = null;

    function mostrarArchivo(file) {
        selectedFile = file;
        getById('fileInfo').classList.remove('d-none');
        getById('fileName').textContent = file.name;
        getById('fileSize').textContent = formatFileSize(file.size);
        getById('submitBtn').disabled = false;
    }

    if (fileInput) fileInput.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) mostrarArchivo(file);
    });

    if (dropZone) dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.add('dragover');
    });

    if (dropZone) dropZone.addEventListener('dragleave', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');
    });

    if (dropZone) dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');

        const file = e.dataTransfer.files[0];
        if (file && (file.type === 'application/pdf' || file.name.endsWith('.pdf'))) {
            mostrarArchivo(file);
        } else {
            showError('Por favor arrastra solo archivos PDF');
        }
    });

    if (ocrForm) ocrForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        if (!selectedFile) {
            showError('Por favor selecciona un archivo PDF');
            return;
        }

        showProgress('Reconociendo el texto... puede tardar unos segundos por página.');
        hideError();

        const formData = new FormData();
        formData.append('file', selectedFile);
        formData.append('language', idioma ? idioma.value : 'spa+eng');

        try {
            const response = await fetch('/ocr/', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'No se pudo reconocer el texto');
            }

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const filename = selectedFile.name.replace(/\.pdf$/i, '') + '_ocr.pdf';

            hideProgress();
            showSuccessModal({
                title: '¡Listo!',
                message: 'El PDF ya tiene el texto reconocido: se puede buscar, copiar y convertir.',
                downloadUrl: url,
                downloadFilename: filename
            });

        } catch (error) {
            hideProgress();
            showError(error.message);
        }
    });

    getById('resetBtn').addEventListener('click', () => {
        selectedFile = null;
        resetForm();
    });
}

// PDF to SVG page
if (getById('pdfToSvgForm')) {
    const pdfToSvgForm = getById('pdfToSvgForm');
    const dropZone = getById('dropZone');
    const fileInput = getById('pdfFile');
    let selectedFile = null;

    if (fileInput) fileInput.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) {
            selectedFile = file;
            showFileInfo(file);
            getById('submitBtn').disabled = false;
        }
    });

    if (dropZone) dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.add('dragover');
    });

    if (dropZone) dropZone.addEventListener('dragleave', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');
    });

    if (dropZone) dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');

        const file = e.dataTransfer.files[0];
        if (file && (file.type === 'application/pdf' || file.name.endsWith('.pdf'))) {
            selectedFile = file;
            showFileInfo(file);
            getById('submitBtn').disabled = false;
        } else {
            showError('Por favor arrastra solo archivos PDF');
        }
    });

    function showFileInfo(file) {
        getById('fileInfo').classList.remove('d-none');
        getById('fileName').textContent = file.name;
        getById('fileSize').textContent = formatFileSize(file.size);
    }

    if (pdfToSvgForm) pdfToSvgForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        if (!selectedFile) {
            showError('Por favor selecciona un archivo PDF');
            return;
        }

        showProgress('Convirtiendo PDF a SVG...');
        hideError();

        const formData = new FormData();
        formData.append('file', selectedFile);

        try {
            const response = await fetch('/pdf-to-svg/', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Error en la conversión');
            }

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const filename = response.headers.get('X-Filename') || selectedFile.name.replace('.pdf', '.svg');

            hideProgress();
            showSuccessModal({
                title: '¡Éxito!',
                message: 'PDF convertido a SVG correctamente.',
                downloadUrl: url,
                downloadFilename: filename
            });

        } catch (error) {
            hideProgress();
            showError(error.message);
        }
    });

    getById('resetBtn').addEventListener('click', () => {
        selectedFile = null;
        resetForm();
    });
}

// PDF to HTML page
if (getById('pdfToHtmlForm')) {
    const pdfToHtmlForm = getById('pdfToHtmlForm');
    const dropZone = getById('dropZone');
    const fileInput = getById('pdfFile');
    let selectedFile = null;

    if (fileInput) fileInput.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) {
            selectedFile = file;
            showFileInfo(file);
            getById('submitBtn').disabled = false;
        }
    });

    if (dropZone) dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.add('dragover');
    });

    if (dropZone) dropZone.addEventListener('dragleave', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');
    });

    if (dropZone) dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');

        const file = e.dataTransfer.files[0];
        if (file && (file.type === 'application/pdf' || file.name.endsWith('.pdf'))) {
            selectedFile = file;
            showFileInfo(file);
            getById('submitBtn').disabled = false;
        } else {
            showError('Por favor arrastra solo archivos PDF');
        }
    });

    function showFileInfo(file) {
        getById('fileInfo').classList.remove('d-none');
        getById('fileName').textContent = file.name;
        getById('fileSize').textContent = formatFileSize(file.size);
    }

    if (pdfToHtmlForm) pdfToHtmlForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        if (!selectedFile) {
            showError('Por favor selecciona un archivo PDF');
            return;
        }

        const embedImages = getById('embedImages')?.checked || false;

        showProgress('Convirtiendo PDF a HTML...');
        hideError();

        const formData = new FormData();
        formData.append('file', selectedFile);
        formData.append('embed_images', embedImages);

        try {
            const response = await fetch('/pdf-to-html/', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Error en la conversión');
            }

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const filename = response.headers.get('X-Filename') || selectedFile.name.replace('.pdf', '.html');

            hideProgress();
            showSuccessModal({
                title: '¡Éxito!',
                message: 'PDF convertido a HTML correctamente.',
                downloadUrl: url,
                downloadFilename: filename
            });

        } catch (error) {
            hideProgress();
            showError(error.message);
        }
    });

    getById('resetBtn').addEventListener('click', () => {
        selectedFile = null;
        resetForm();
    });
}

// Markdown to PDF page
if (getById('markdownToPdfForm')) {
    const markdownToPdfForm = getById('markdownToPdfForm');
    const dropZone = getById('dropZone');
    const fileInput = getById('markdownFile');
    let selectedFile = null;

    if (fileInput) fileInput.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) {
            selectedFile = file;
            showFileInfo(file);
            getById('submitBtn').disabled = false;
        }
    });

    if (dropZone) dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.add('dragover');
    });

    if (dropZone) dropZone.addEventListener('dragleave', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');
    });

    if (dropZone) dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');

        const file = e.dataTransfer.files[0];
        const validExtensions = ['.md', '.markdown'];
        if (file && validExtensions.some(ext => file.name.toLowerCase().endsWith(ext))) {
            selectedFile = file;
            showFileInfo(file);
            getById('submitBtn').disabled = false;
        } else {
            showError('Por favor arrastra solo archivos Markdown');
        }
    });

    function showFileInfo(file) {
        getById('fileInfo').classList.remove('d-none');
        getById('fileName').textContent = file.name;
        getById('fileSize').textContent = formatFileSize(file.size);
    }

    if (markdownToPdfForm) markdownToPdfForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        if (!selectedFile) {
            showError('Por favor selecciona un archivo Markdown');
            return;
        }

        showProgress('Convirtiendo Markdown a PDF...');
        hideError();

        const formData = new FormData();
        formData.append('file', selectedFile);

        try {
            const response = await fetch('/markdown-to-pdf/', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Error en la conversión');
            }

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const filename = response.headers.get('X-Filename') || selectedFile.name.replace(/\.(md|markdown)$/, '.pdf');

            hideProgress();
            showSuccessModal({
                title: '¡Éxito!',
                message: 'Markdown convertido a PDF correctamente.',
                downloadUrl: url,
                downloadFilename: filename
            });

        } catch (error) {
            hideProgress();
            showError(error.message);
        }
    });

    getById('resetBtn').addEventListener('click', () => {
        selectedFile = null;
        resetForm();
    });
}

// Word to PDF page
if (getById('wordToPdfForm')) {
    const wordToPdfForm = getById('wordToPdfForm');
    const dropZone = getById('dropZone');
    const fileInput = getById('wordFile');
    let selectedFile = null;

    if (fileInput) fileInput.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) {
            selectedFile = file;
            showWordFileInfo(file);
            getById('submitBtn').disabled = false;
        }
    });

    if (dropZone) dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.add('dragover');
    });

    if (dropZone) dropZone.addEventListener('dragleave', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');
    });

    if (dropZone) dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');

        const file = e.dataTransfer.files[0];
        if (file && (file.name.toLowerCase().endsWith('.doc') || file.name.toLowerCase().endsWith('.docx') || file.name.toLowerCase().endsWith('.odt'))) {
            selectedFile = file;
            showWordFileInfo(file);
            getById('submitBtn').disabled = false;
        } else {
            showError('Por favor arrastra solo archivos Word (.doc, .docx, .odt)');
        }
    });

    function showWordFileInfo(file) {
        getById('fileInfo').classList.remove('d-none');
        getById('fileName').textContent = file.name;
        getById('fileSize').textContent = formatFileSize(file.size);
    }

    if (wordToPdfForm) wordToPdfForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        if (!selectedFile) {
            showError('Por favor selecciona un archivo Word');
            return;
        }

        showProgress('Convirtiendo Word a PDF...');
        hideError();

        const formData = new FormData();
        formData.append('file', selectedFile);

        try {
            const response = await fetch('/word-to-pdf/', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Error en la conversión');
            }

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const filename = response.headers.get('X-Filename') || selectedFile.name.replace(/\.(doc|docx|odt)$/i, '.pdf');

            hideProgress();
            showSuccessModal({
                title: '¡Éxito!',
                message: 'Word convertido a PDF correctamente.',
                downloadUrl: url,
                downloadFilename: filename
            });

        } catch (error) {
            hideProgress();
            showError(error.message);
        }
    });

    getById('resetBtn').addEventListener('click', () => {
        selectedFile = null;
        resetForm();
    });
}

// PowerPoint to PDF page
if (getById('powerpointToPdfForm')) {
    const powerpointToPdfForm = getById('powerpointToPdfForm');
    const dropZone = getById('dropZone');
    const fileInput = getById('powerpointFile');
    let selectedFile = null;

    if (fileInput) fileInput.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) {
            selectedFile = file;
            showPowerpointFileInfo(file);
            getById('submitBtn').disabled = false;
        }
    });

    if (dropZone) dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.add('dragover');
    });

    if (dropZone) dropZone.addEventListener('dragleave', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');
    });

    if (dropZone) dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');

        const file = e.dataTransfer.files[0];
        if (file && (file.name.toLowerCase().endsWith('.ppt') || file.name.toLowerCase().endsWith('.pptx') || file.name.toLowerCase().endsWith('.odp'))) {
            selectedFile = file;
            showPowerpointFileInfo(file);
            getById('submitBtn').disabled = false;
        } else {
            showError('Por favor arrastra solo archivos PowerPoint (.ppt, .pptx, .odp)');
        }
    });

    function showPowerpointFileInfo(file) {
        getById('fileInfo').classList.remove('d-none');
        getById('fileName').textContent = file.name;
        getById('fileSize').textContent = formatFileSize(file.size);
    }

    if (powerpointToPdfForm) powerpointToPdfForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        if (!selectedFile) {
            showError('Por favor selecciona un archivo PowerPoint');
            return;
        }

        showProgress('Convirtiendo PowerPoint a PDF...');
        hideError();

        const formData = new FormData();
        formData.append('file', selectedFile);

        try {
            const response = await fetch('/powerpoint-to-pdf/', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Error en la conversión');
            }

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const filename = response.headers.get('X-Filename') || selectedFile.name.replace(/\.(ppt|pptx|odp)$/i, '.pdf');

            hideProgress();
            showSuccessModal({
                title: '¡Éxito!',
                message: 'PowerPoint convertido a PDF correctamente.',
                downloadUrl: url,
                downloadFilename: filename
            });

        } catch (error) {
            hideProgress();
            showError(error.message);
        }
    });

    getById('resetBtn').addEventListener('click', () => {
        selectedFile = null;
        resetForm();
    });
}

// Excel to PDF page
if (getById('excelToPdfForm')) {
    const excelToPdfForm = getById('excelToPdfForm');
    const dropZone = getById('dropZone');
    const fileInput = getById('excelFile');
    let selectedFile = null;

    if (fileInput) fileInput.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) {
            selectedFile = file;
            showExcelFileInfo(file);
            getById('submitBtn').disabled = false;
        }
    });

    if (dropZone) dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.add('dragover');
    });

    if (dropZone) dropZone.addEventListener('dragleave', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');
    });

    if (dropZone) dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove('dragover');

        const file = e.dataTransfer.files[0];
        if (file && (file.name.toLowerCase().endsWith('.xls') || file.name.toLowerCase().endsWith('.xlsx') || file.name.toLowerCase().endsWith('.ods'))) {
            selectedFile = file;
            showExcelFileInfo(file);
            getById('submitBtn').disabled = false;
        } else {
            showError('Por favor arrastra solo archivos Excel (.xls, .xlsx, .ods)');
        }
    });

    function showExcelFileInfo(file) {
        getById('fileInfo').classList.remove('d-none');
        getById('fileName').textContent = file.name;
        getById('fileSize').textContent = formatFileSize(file.size);
    }

    if (excelToPdfForm) excelToPdfForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        if (!selectedFile) {
            showError('Por favor selecciona un archivo Excel');
            return;
        }

        showProgress('Convirtiendo Excel a PDF...');
        hideError();

        const formData = new FormData();
        formData.append('file', selectedFile);

        try {
            const response = await fetch('/excel-to-pdf/', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Error en la conversión');
            }

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const filename = response.headers.get('X-Filename') || selectedFile.name.replace(/\.(xls|xlsx|ods)$/i, '.pdf');

            hideProgress();
            showSuccessModal({
                title: '¡Éxito!',
                message: 'Excel convertido a PDF correctamente.',
                downloadUrl: url,
                downloadFilename: filename
            });

        } catch (error) {
            hideProgress();
            showError(error.message);
        }
    });

    getById('resetBtn').addEventListener('click', () => {
        selectedFile = null;
        resetForm();
    });
}

document.addEventListener('DOMContentLoaded', function() {
    initializeSuccessModal();
});
