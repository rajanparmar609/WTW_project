/**
 * Business Research Assistant - Options Page Logic
 * Handles all settings management, API connections, and UI interactions
 */

// State
let currentSection = 'general';
let settings = {};
let connectionCheckInProgress = false;

// Default settings
const DEFAULT_SETTINGS = {
  // General
  apiUrl: 'https://wtw-project.onrender.com/api/v1',
  defaultDelay: 2,
  defaultMaxWebsites: 50,
  defaultTimeout: 30,
  defaultConcurrent: 3,
  defaultFastMode: false,
  defaultExtractEmail: true,
  defaultExtractPhone: true,
  defaultExtractLatLng: true,
  defaultDuplicateDetection: true,

  // API Keys
  googleMapsKey: '',
  googlePlacesKey: '',
  usePlacesNew: true,

  // Extraction
  searchMode: 'normal',
  customDelay: 2,
  customMaxWebsites: 50,
  customTimeout: 30,
  customConcurrent: 3,
  customBackoff: 1,
  customRetries: 3,
  extractEmail: true,
  extractPhone: true,
  extractLatLng: true,
  extractHours: true,
  extractSocial: true,
  extractCategory: true,
  enableDuplicateDetection: true,
  duplicateThreshold: 85,
  duplicateSamePlaceId: true,

  // Website Research
  respectRobots: true,
  followRedirects: true,
  verifySSL: true,
  maxPagesPerSite: 10,
  requestDelay: 2000,
  maxDepth: 2,
  contactPaths: `/contact
/contact-us
/about
/about-us
/get-in-touch
/reach-us
/enquiry
/support`,
  userAgent: 'BusinessResearchBot/1.0 (+https://example.com/bot)',

  // Data & Export
  autoSaveResults: true,
  saveRawData: false,
  maxHistoryJobs: 100,
  autoCleanupDays: 90,
  defaultExportFormat: 'csv',
  exportVerifiedOnly: false,
  exportHeaders: true,
  exportBom: true,
  exportFields: {
    serial_number: true,
    keyword: true,
    location: true,
    company_name: true,
    category: true,
    website: true,
    phone: true,
    email: true,
    address: true,
    rating: true,
    reviews_count: true,
    hours: true,
    data_source: true,
    verification_status: true,
  },

  // Advanced
  logLevel: 'info',
  logToConsole: true,
  logApiRequests: false,
  cacheTtl: 30,
  enableCache: true,
  compressRequests: false,
  devMode: false,
  mockApi: false,
};

// DOM Elements
const elements = {
  // Navigation
  navButtons: document.querySelectorAll('.nav-btn'),
  sections: document.querySelectorAll('.options-section'),

  // General
  apiUrl: document.getElementById('api-url'),
  btnTestConnection: document.getElementById('btn-test-connection'),
  connectionStatus: document.getElementById('connection-status'),
  defaultDelay: document.getElementById('default-delay'),
  defaultMaxWebsites: document.getElementById('default-max-websites'),
  defaultTimeout: document.getElementById('default-timeout'),
  defaultConcurrent: document.getElementById('default-concurrent'),
  defaultFastMode: document.getElementById('default-fast-mode'),
  defaultExtractEmail: document.getElementById('default-extract-email'),
  defaultExtractPhone: document.getElementById('default-extract-phone'),
  defaultExtractLatLng: document.getElementById('default-extract-latlng'),
  defaultDuplicateDetection: document.getElementById('default-duplicate-detection'),

  // API Keys
  googleMapsKey: document.getElementById('google-maps-key'),
  googlePlacesKey: document.getElementById('google-places-key'),
  toggleMapsKey: document.getElementById('toggle-maps-key'),
  togglePlacesKey: document.getElementById('toggle-places-key'),
  usePlacesNew: document.getElementById('use-places-new'),
  btnTestGoogleApi: document.getElementById('btn-test-google-api'),
  googleApiStatus: document.getElementById('google-api-status'),

  // Extraction
  searchModeRadios: document.querySelectorAll('input[name="search-mode"]'),
  customModeSettings: document.getElementById('custom-mode-settings'),
  customDelay: document.getElementById('custom-delay'),
  customMaxWebsites: document.getElementById('custom-max-websites'),
  customTimeout: document.getElementById('custom-timeout'),
  customConcurrent: document.getElementById('custom-concurrent'),
  customBackoff: document.getElementById('custom-backoff'),
  customRetries: document.getElementById('custom-retries'),
  extractEmail: document.getElementById('extract-email'),
  extractPhone: document.getElementById('extract-phone'),
  extractLatLng: document.getElementById('extract-latlng'),
  extractHours: document.getElementById('extract-hours'),
  extractSocial: document.getElementById('extract-social'),
  extractCategory: document.getElementById('extract-category'),
  enableDuplicateDetection: document.getElementById('enable-duplicate-detection'),
  duplicateThreshold: document.getElementById('duplicate-threshold'),
  duplicateSamePlaceId: document.getElementById('duplicate-same-place-id'),

  // Website Research
  respectRobots: document.getElementById('respect-robots'),
  followRedirects: document.getElementById('follow-redirects'),
  verifySSL: document.getElementById('verify-ssl'),
  maxPagesPerSite: document.getElementById('max-pages-per-site'),
  requestDelay: document.getElementById('request-delay'),
  maxDepth: document.getElementById('max-depth'),
  contactPaths: document.getElementById('contact-paths'),
  userAgent: document.getElementById('user-agent'),

  // Data & Export
  autoSaveResults: document.getElementById('auto-save-results'),
  saveRawData: document.getElementById('save-raw-data'),
  maxHistoryJobs: document.getElementById('max-history-jobs'),
  autoCleanupDays: document.getElementById('auto-cleanup-days'),
  defaultExportFormat: document.getElementById('default-export-format'),
  exportVerifiedOnly: document.getElementById('export-verified-only'),
  exportHeaders: document.getElementById('export-headers'),
  exportBom: document.getElementById('export-bom'),
  exportFieldCheckboxes: document.querySelectorAll('.field-groups input[type="checkbox"]'),
  btnExportAllData: document.getElementById('btn-export-all-data'),
  btnClearHistory: document.getElementById('btn-clear-history'),
  btnClearAllData: document.getElementById('btn-clear-all-data'),

  // Advanced
  logLevel: document.getElementById('log-level'),
  logToConsole: document.getElementById('log-to-console'),
  logApiRequests: document.getElementById('log-api-requests'),
  cacheTtl: document.getElementById('cache-ttl'),
  enableCache: document.getElementById('enable-cache'),
  compressRequests: document.getElementById('compress-requests'),
  devMode: document.getElementById('dev-mode'),
  mockApi: document.getElementById('mock-api'),
  btnOpenDevtools: document.getElementById('btn-open-devtools'),
  btnViewLogs: document.getElementById('btn-view-logs'),
  btnBackupSettings: document.getElementById('btn-backup-settings'),
  btnRestoreSettings: document.getElementById('btn-restore-settings'),
  btnResetAll: document.getElementById('btn-reset-all'),

  // Footer
  btnSaveAll: document.getElementById('btn-save-all'),
  saveStatus: document.getElementById('save-status'),

  // Back to popup
  btnBackToPopup: document.getElementById('btn-back-to-popup'),
};

// Initialize
document.addEventListener('DOMContentLoaded', async () => {
  await loadSettings();
  setupEventListeners();
  updateUIFromSettings();
  showSection('general');
});

// Load settings from storage
async function loadSettings() {
  return new Promise((resolve) => {
    chrome.storage.local.get(['bra_settings', 'bra_google_keys'], (data) => {
      const storedSettings = data.bra_settings || {};
      const storedKeys = data.bra_google_keys || {};

      // Merge with defaults
      settings = { ...DEFAULT_SETTINGS, ...storedSettings };

      // Handle API keys separately (more secure)
      if (storedKeys.googleMapsKey) {
        settings.googleMapsKey = storedKeys.googleMapsKey;
      }
      if (storedKeys.googlePlacesKey) {
        settings.googlePlacesKey = storedKeys.googlePlacesKey;
      }

      resolve();
    });
  });
}

// Save settings to storage
async function saveSettings() {
  return new Promise((resolve) => {
    // Separate API keys for more secure storage
    const { googleMapsKey, googlePlacesKey, ...otherSettings } = settings;

    chrome.storage.local.set({
      bra_settings: otherSettings,
      bra_google_keys: {
        googleMapsKey,
        googlePlacesKey,
      },
    }, resolve);
  });
}

// Setup all event listeners
function setupEventListeners() {
  // Navigation
  elements.navButtons.forEach(btn => {
    btn.addEventListener('click', () => {
      const section = btn.dataset.section;
      showSection(section);
    });
  });

  // Back to popup
  elements.btnBackToPopup.addEventListener('click', () => {
    window.close();
    chrome.action.openPopup();
  });

  // General - Connection test
  elements.btnTestConnection.addEventListener('click', testBackendConnection);

  // API Keys - Toggle visibility
  elements.toggleMapsKey.addEventListener('click', () => togglePasswordVisibility(elements.googleMapsKey, elements.toggleMapsKey));
  elements.togglePlacesKey.addEventListener('click', () => togglePasswordVisibility(elements.googlePlacesKey, elements.togglePlacesKey));

  // API Keys - Test Google API
  elements.btnTestGoogleApi.addEventListener('click', testGoogleApi);

  // Extraction - Search mode
  elements.searchModeRadios.forEach(radio => {
    radio.addEventListener('change', handleSearchModeChange);
  });

  // Data & Export - Export actions
  elements.btnExportAllData.addEventListener('click', exportAllData);
  elements.btnClearHistory.addEventListener('click', clearSearchHistory);
  elements.btnClearAllData.addEventListener('click', clearAllData);

  // Advanced - Developer tools
  elements.btnOpenDevtools.addEventListener('click', () => chrome.devtools.panels.openResource('devtools://devtools/bundled/inspector.html', false));
  elements.btnViewLogs.addEventListener('click', viewLogs);
  elements.btnBackupSettings.addEventListener('click', backupSettings);
  elements.btnRestoreSettings.addEventListener('click', restoreSettings);
  elements.btnResetAll.addEventListener('click', resetAllSettings);

  // Footer - Save all
  elements.btnSaveAll.addEventListener('click', saveAllSettings);

  // Input change handlers - update settings object in real-time
  setupInputChangeHandlers();
}

// Setup input change handlers
function setupInputChangeHandlers() {
  const inputs = document.querySelectorAll('input, select, textarea');

  inputs.forEach(input => {
    const eventType = input.type === 'checkbox' || input.type === 'radio' ? 'change' : 'input';
    input.addEventListener(eventType, () => {
      updateSettingsFromUI(input);
      showSaveStatus('pending');
    });
  });
}

// Update settings object from UI input
function updateSettingsFromUI(input) {
  const { id, type, value, checked, name } = input;

  if (!id) return;

  if (type === 'checkbox') {
    settings[id] = checked;
  } else if (type === 'radio') {
    if (checked) {
      settings[name] = value;
    }
  } else if (type === 'number') {
    settings[id] = parseFloat(value) || 0;
  } else {
    settings[id] = value;
  }

  // Handle special cases
  if (id === 'contactPaths') {
    settings.contactPaths = value;
  }
}

// Update UI from settings object
function updateUIFromSettings() {
  // General
  elements.apiUrl.value = settings.apiUrl;
  elements.defaultDelay.value = settings.defaultDelay;
  elements.defaultMaxWebsites.value = settings.defaultMaxWebsites;
  elements.defaultTimeout.value = settings.defaultTimeout;
  elements.defaultConcurrent.value = settings.defaultConcurrent;
  elements.defaultFastMode.checked = settings.defaultFastMode;
  elements.defaultExtractEmail.checked = settings.defaultExtractEmail;
  elements.defaultExtractPhone.checked = settings.defaultExtractPhone;
  elements.defaultExtractLatLng.checked = settings.defaultExtractLatLng;
  elements.defaultDuplicateDetection.checked = settings.defaultDuplicateDetection;

  // API Keys
  elements.googleMapsKey.value = settings.googleMapsKey || '';
  elements.googlePlacesKey.value = settings.googlePlacesKey || '';
  elements.usePlacesNew.checked = settings.usePlacesNew;

  // Extraction
  const searchModeRadio = document.querySelector(`input[name="search-mode"][value="${settings.searchMode}"]`);
  if (searchModeRadio) {
    searchModeRadio.checked = true;
  }
  handleSearchModeChange(); // Update custom settings visibility

  elements.customDelay.value = settings.customDelay;
  elements.customMaxWebsites.value = settings.customMaxWebsites;
  elements.customTimeout.value = settings.customTimeout;
  elements.customConcurrent.value = settings.customConcurrent;
  elements.customBackoff.value = settings.customBackoff;
  elements.customRetries.value = settings.customRetries;

  elements.extractEmail.checked = settings.extractEmail;
  elements.extractPhone.checked = settings.extractPhone;
  elements.extractLatLng.checked = settings.extractLatLng;
  elements.extractHours.checked = settings.extractHours;
  elements.extractSocial.checked = settings.extractSocial;
  elements.extractCategory.checked = settings.extractCategory;

  elements.enableDuplicateDetection.checked = settings.enableDuplicateDetection;
  elements.duplicateThreshold.value = settings.duplicateThreshold;
  elements.duplicateSamePlaceId.checked = settings.duplicateSamePlaceId;

  // Website Research
  elements.respectRobots.checked = settings.respectRobots;
  elements.followRedirects.checked = settings.followRedirects;
  elements.verifySSL.checked = settings.verifySSL;
  elements.maxPagesPerSite.value = settings.maxPagesPerSite;
  elements.requestDelay.value = settings.requestDelay;
  elements.maxDepth.value = settings.maxDepth;
  elements.contactPaths.value = settings.contactPaths;
  elements.userAgent.value = settings.userAgent;

  // Data & Export
  elements.autoSaveResults.checked = settings.autoSaveResults;
  elements.saveRawData.checked = settings.saveRawData;
  elements.maxHistoryJobs.value = settings.maxHistoryJobs;
  elements.autoCleanupDays.value = settings.autoCleanupDays;
  elements.defaultExportFormat.value = settings.defaultExportFormat;
  elements.exportVerifiedOnly.checked = settings.exportVerifiedOnly;
  elements.exportHeaders.checked = settings.exportHeaders;
  elements.exportBom.checked = settings.exportBom;

  // Export fields
  elements.exportFieldCheckboxes.forEach(checkbox => {
    checkbox.checked = settings.exportFields[checkbox.value] !== false;
  });

  // Advanced
  elements.logLevel.value = settings.logLevel;
  elements.logToConsole.checked = settings.logToConsole;
  elements.logApiRequests.checked = settings.logApiRequests;
  elements.cacheTtl.value = settings.cacheTtl;
  elements.enableCache.checked = settings.enableCache;
  elements.compressRequests.checked = settings.compressRequests;
  elements.devMode.checked = settings.devMode;
  elements.mockApi.checked = settings.mockApi;
}

// Show section
function showSection(sectionName) {
  // Update nav buttons
  elements.navButtons.forEach(btn => {
    btn.classList.toggle('active', btn.dataset.section === sectionName);
  });

  // Update sections
  elements.sections.forEach(section => {
    section.classList.toggle('active', section.id === `section-${sectionName}`);
  });

  currentSection = sectionName;
}

// Toggle password visibility
function togglePasswordVisibility(input, button) {
  const isPassword = input.type === 'password';
  input.type = isPassword ? 'text' : 'password';

  const svg = button.querySelector('svg');
  if (isPassword) {
    svg.innerHTML = `
      <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"></path>
      <line x1="1" y1="1" x2="23" y2="23"></line>
    `;
  } else {
    svg.innerHTML = `
      <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"></path>
      <circle cx="12" cy="12" r="3"></circle>
    `;
  }
}

// Handle search mode change
function handleSearchModeChange() {
  const selectedMode = document.querySelector('input[name="search-mode"]:checked')?.value;
  if (selectedMode) {
    settings.searchMode = selectedMode;
  }
  elements.customModeSettings.style.display = selectedMode === 'custom' ? 'block' : 'none';
}

// Test backend connection
async function testBackendConnection() {
  if (connectionCheckInProgress) return;

  connectionCheckInProgress = true;
  elements.btnTestConnection.disabled = true;
  elements.btnTestConnection.innerHTML = `
    <svg class="btn-loader" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
      <circle cx="12" cy="12" r="10" stroke-opacity="0.25"></circle>
      <path d="M12 2a10 10 0 0 1 10 10" stroke-opacity="1"></path>
    </svg>
    Testing...
  `;

  elements.connectionStatus.className = 'connection-status testing';
  elements.connectionStatus.querySelector('.status-text').textContent = 'Testing connection...';

  try {
    const response = await fetch(`${settings.apiUrl}/health`, {
      method: 'GET',
      headers: { 'Content-Type': 'application/json' },
      signal: AbortSignal.timeout(5000),
    });

    if (response.ok) {
      elements.connectionStatus.className = 'connection-status connected';
      elements.connectionStatus.querySelector('.status-text').textContent = 'Connected to backend';
      showNotification('Backend connection successful!', 'success');
    } else {
      throw new Error(`HTTP ${response.status}`);
    }
  } catch (error) {
    elements.connectionStatus.className = 'connection-status error';
    elements.connectionStatus.querySelector('.status-text').textContent = 'Connection failed';
    showNotification(`Connection failed: ${error.message}`, 'error');
  } finally {
    connectionCheckInProgress = false;
    elements.btnTestConnection.disabled = false;
    elements.btnTestConnection.innerHTML = `
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path>
        <polyline points="22 4 12 14.01 9 11.01"></polyline>
      </svg>
      Test Connection
    `;
  }
}

// Test Google API
async function testGoogleApi() {
  const apiKey = settings.googleMapsKey;
  if (!apiKey) {
    showNotification('Please enter a Google Maps API key first', 'warning');
    return;
  }

  elements.btnTestGoogleApi.disabled = true;
  elements.btnTestGoogleApi.innerHTML = `
    <svg class="btn-loader" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
      <circle cx="12" cy="12" r="10" stroke-opacity="0.25"></circle>
      <path d="M12 2a10 10 0 0 1 10 10" stroke-opacity="1"></path>
    </svg>
    Testing...
  `;

  elements.googleApiStatus.className = 'connection-status testing';
  elements.googleApiStatus.textContent = 'Testing Google API...';

  try {
    // Test with a simple Places API call
    const response = await fetch(
      `https://places.googleapis.com/v1/places:searchText?key=${apiKey}`,
      {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Goog-FieldMask': 'places.id',
        },
        body: JSON.stringify({
          textQuery: 'test',
          maxResultCount: 1,
        }),
        signal: AbortSignal.timeout(10000),
      }
    );

    if (response.ok) {
      elements.googleApiStatus.className = 'connection-status connected';
      elements.googleApiStatus.textContent = 'Google API key is valid';
      showNotification('Google API connection successful!', 'success');
    } else if (response.status === 403) {
      throw new Error('API key invalid or Places API not enabled');
    } else if (response.status === 400) {
      // Might be using old API
      throw new Error('Check if using Places API (New) and API is enabled');
    } else {
      throw new Error(`HTTP ${response.status}`);
    }
  } catch (error) {
    elements.googleApiStatus.className = 'connection-status error';
    elements.googleApiStatus.textContent = 'Google API test failed';
    showNotification(`Google API test failed: ${error.message}`, 'error');
  } finally {
    elements.btnTestGoogleApi.disabled = false;
    elements.btnTestGoogleApi.innerHTML = `
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path>
        <polyline points="22 4 12 14.01 9 11.01"></polyline>
      </svg>
      Test Google API
    `;
  }
}

// Export all data
async function exportAllData() {
  if (!confirm('Export all business data? This may take a while for large datasets.')) {
    return;
  }

  try {
    showNotification('Preparing export...', 'info');

    const response = await fetch(`${settings.apiUrl}/exports/preview`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        format: settings.defaultExportFormat,
        fields: Object.keys(settings.exportFields).filter(k => settings.exportFields[k]),
        verified_only: settings.exportVerifiedOnly,
      }),
    });

    if (!response.ok) {
      throw new Error('Failed to generate export');
    }

    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const timestamp = new Date().toISOString().slice(0, 19).replace(/:/g, '-');
    const extension = settings.defaultExportFormat === 'excel' ? 'xlsx' : settings.defaultExportFormat;
    const filename = `business-research-export-${timestamp}.${extension}`;

    await chrome.downloads.download({
      url,
      filename,
      saveAs: true,
    });

    setTimeout(() => URL.revokeObjectURL(url), 10000);
    showNotification('Export downloaded successfully!', 'success');
  } catch (error) {
    showNotification(`Export failed: ${error.message}`, 'error');
  }
}

// Clear search history
async function clearSearchHistory() {
  if (!confirm('Clear all search history? This cannot be undone.')) {
    return;
  }

  try {
    const response = await fetch(`${settings.apiUrl}/search-jobs/history`, {
      method: 'DELETE',
    });

    if (response.ok) {
      showNotification('Search history cleared', 'success');
    } else {
      throw new Error('Failed to clear history');
    }
  } catch (error) {
    showNotification(`Failed to clear history: ${error.message}`, 'error');
  }
}

// Clear all data
async function clearAllData() {
  if (!confirm('⚠️ This will delete ALL data including businesses, jobs, and exports. This cannot be undone!\n\nType "DELETE" to confirm:')) {
    return;
  }

  // Double confirmation with text input
  const confirmation = prompt('Type "DELETE" to confirm complete data removal:');
  if (confirmation !== 'DELETE') {
    showNotification('Operation cancelled', 'info');
    return;
  }

  try {
    const response = await fetch(`${settings.apiUrl}/admin/clear-all-data`, {
      method: 'DELETE',
    });

    if (response.ok) {
      showNotification('All data cleared successfully', 'success');
    } else {
      throw new Error('Failed to clear data');
    }
  } catch (error) {
    showNotification(`Failed to clear data: ${error.message}`, 'error');
  }
}

// View logs
function viewLogs() {
  chrome.tabs.create({ url: chrome.runtime.getURL('logs.html') });
}

// Backup settings
function backupSettings() {
  const backup = {
    version: '1.0.0',
    timestamp: new Date().toISOString(),
    settings: { ...settings },
  };

  // Remove sensitive data
  delete backup.settings.googleMapsKey;
  delete backup.settings.googlePlacesKey;

  const blob = new Blob([JSON.stringify(backup, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const timestamp = new Date().toISOString().slice(0, 19).replace(/:/g, '-');

  chrome.downloads.download({
    url,
    filename: `bra-settings-backup-${timestamp}.json`,
    saveAs: true,
  });

  setTimeout(() => URL.revokeObjectURL(url), 10000);
  showNotification('Settings backup downloaded', 'success');
}

// Restore settings
function restoreSettings() {
  const input = document.createElement('input');
  input.type = 'file';
  input.accept = '.json';
  input.onchange = async (e) => {
    const file = e.target.files[0];
    if (!file) return;

    try {
      const text = await file.text();
      const backup = JSON.parse(text);

      if (!backup.settings) {
        throw new Error('Invalid backup file format');
      }

      // Merge with defaults, preserving API keys
      const currentKeys = {
        googleMapsKey: settings.googleMapsKey,
        googlePlacesKey: settings.googlePlacesKey,
      };

      settings = { ...DEFAULT_SETTINGS, ...backup.settings, ...currentKeys };
      await saveSettings();
      updateUIFromSettings();
      showNotification('Settings restored successfully', 'success');
    } catch (error) {
      showNotification(`Restore failed: ${error.message}`, 'error');
    }
  };
  input.click();
}

// Reset all settings
async function resetAllSettings() {
  if (!confirm('Reset all settings to defaults? This cannot be undone.')) {
    return;
  }

  if (!confirm('Are you sure? All custom settings will be lost.')) {
    return;
  }

  settings = { ...DEFAULT_SETTINGS };
  await saveSettings();
  updateUIFromSettings();
  showNotification('All settings reset to defaults', 'success');
}

// Save all settings
async function saveAllSettings() {
  elements.btnSaveAll.disabled = true;
  elements.btnSaveAll.innerHTML = `
    <svg class="btn-loader" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
      <circle cx="12" cy="12" r="10" stroke-opacity="0.25"></circle>
      <path d="M12 2a10 10 0 0 1 10 10" stroke-opacity="1"></path>
    </svg>
    Saving...
  `;

  try {
    await saveSettings();
    showSaveStatus('saved');

    // Also notify background script
    chrome.runtime.sendMessage({ type: 'SETTINGS_UPDATED', settings });

    // Test backend connection with new URL
    if (!connectionCheckInProgress) {
      testBackendConnection();
    }
  } catch (error) {
    showSaveStatus('error');
    showNotification(`Save failed: ${error.message}`, 'error');
  } finally {
    elements.btnSaveAll.disabled = false;
    elements.btnSaveAll.innerHTML = `
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"></path>
        <polyline points="17 21 17 13 7 13 7 21"></polyline>
        <polyline points="7 3 7 8 15 8"></polyline>
      </svg>
      Save All Settings
    `;
  }
}

// Show save status
function showSaveStatus(status) {
  const statusEl = elements.saveStatus;
  statusEl.className = 'save-status';

  switch (status) {
    case 'saved':
      statusEl.textContent = 'Settings saved';
      statusEl.classList.add('saved');
      setTimeout(() => {
        statusEl.textContent = '';
        statusEl.className = 'save-status';
      }, 3000);
      break;
    case 'pending':
      statusEl.textContent = 'Unsaved changes';
      statusEl.className = 'save-status';
      break;
    case 'error':
      statusEl.textContent = 'Save failed';
      statusEl.classList.add('error');
      break;
  }
}

// Show notification
function showNotification(message, type = 'info') {
  // Use Chrome notifications API
  chrome.notifications.create({
    type: 'basic',
    iconUrl: 'icons/icon48.png',
    title: 'Business Research Assistant',
    message,
    priority: type === 'error' ? 2 : 1,
  });
}

// Handle messages from background script
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  switch (message.type) {
    case 'SETTINGS_UPDATED':
      // Reload settings if updated from another context
      loadSettings().then(updateUIFromSettings);
      break;
  }
});

// Periodic save indicator
setInterval(() => {
  const statusEl = elements.saveStatus;
  if (statusEl.textContent === 'Unsaved changes') {
    // Keep showing pending status
  }
}, 5000);

console.log('Business Research Assistant options page loaded');