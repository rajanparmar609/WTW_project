/**
 * Business Research Assistant - Background Service Worker
 * Handles background tasks, messaging, and extension lifecycle
 */

// Extension configuration
const API_BASE_URL = 'https://wtw-project.onrender.com/api/v1';

// State
let activeJobs = new Map();
let sidePanelOpen = false;

// Install/Update handler
chrome.runtime.onInstalled.addListener((details) => {
  console.log('Business Research Assistant installed/updated:', details.reason);

  if (details.reason === 'install') {
    // Set default settings
    chrome.storage.local.set({
      'bra_settings': {
        fastMode: false,
        extractEmail: true,
        extractPhone: true,
        extractLatLng: true,
        duplicateDetection: true,
        delay: 2,
        maxWebsites: 50,
        timeout: 30,
        concurrent: 3,
      },
      'bra_keywords': [],
      'bra_locations': [],
    });

    // Open welcome page or side panel
    chrome.sidePanel.setOptions({
      path: 'sidepanel.html',
      enabled: true,
    });
  }
});

// Startup handler
chrome.runtime.onStartup.addListener(() => {
  console.log('Extension startup');
  initializeExtension();
});

async function initializeExtension() {
  // Ensure side panel is configured
  await chrome.sidePanel.setOptions({
    path: 'sidepanel.html',
    enabled: true,
  });

  // Check for any running jobs that need to be restored
  const data = await chrome.storage.local.get(['bra_active_jobs']);
  if (data.bra_active_jobs) {
    for (const jobId of data.bra_active_jobs) {
      activeJobs.set(jobId, { status: 'restoring' });
      // Could resume job here if needed
    }
  }
}

// Message handling
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  handleMessage(message, sender, sendResponse);
  return true; // Keep message channel open for async responses
});

async function handleMessage(message, sender, sendResponse) {
  try {
    switch (message.type) {
      case 'PING':
        sendResponse({ success: true, message: 'pong' });
        break;

      case 'GET_API_URL':
        sendResponse({ success: true, url: API_BASE_URL });
        break;

      case 'CHECK_BACKEND':
        const connected = await checkBackendConnection();
        sendResponse({ success: true, connected });
        break;

      case 'START_JOB':
        const job = await startJobFromBackground(message.data);
        sendResponse({ success: true, job });
        break;

      case 'GET_JOB_PROGRESS':
        const progress = await getJobProgress(message.jobId);
        sendResponse({ success: true, progress });
        break;

      case 'OPEN_SIDE_PANEL':
        await openSidePanel(sender.tab?.windowId);
        sendResponse({ success: true });
        break;

      case 'DOWNLOAD_FILE':
        await downloadFile(message.data, message.filename, message.mimeType);
        sendResponse({ success: true });
        break;

      case 'GET_SETTINGS':
        const settings = await getSettings();
        sendResponse({ success: true, settings });
        break;

      case 'SAVE_SETTINGS':
        await saveSettings(message.settings);
        sendResponse({ success: true });
        break;

      default:
        sendResponse({ success: false, error: 'Unknown message type' });
    }
  } catch (error) {
    console.error('Background message error:', error);
    sendResponse({ success: false, error: error.message });
  }
}

async function checkBackendConnection() {
  try {
    const response = await fetch(`${API_BASE_URL}/health`, {
      method: 'GET',
      headers: { 'Content-Type': 'application/json' },
    });
    return response.ok;
  } catch {
    return false;
  }
}

async function startJobFromBackground(data) {
  const response = await fetch(`${API_BASE_URL}/search-jobs/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || 'Failed to create job');
  }

  const job = await response.json();

  // Start the job
  const startResponse = await fetch(`${API_BASE_URL}/search-jobs/${job.id}/start`, {
    method: 'POST',
  });

  if (!startResponse.ok) {
    throw new Error('Failed to start job');
  }

  // Track active job
  activeJobs.set(job.id, { status: 'running', ...job });
  await saveActiveJobs();

  return job;
}

async function getJobProgress(jobId) {
  const response = await fetch(`${API_BASE_URL}/search-jobs/${jobId}/progress`);
  if (!response.ok) {
    throw new Error('Failed to get progress');
  }
  return response.json();
}

async function openSidePanel(windowId) {
  try {
    await chrome.sidePanel.open({ windowId: windowId || (await chrome.windows.getCurrent()).id });
    sidePanelOpen = true;
  } catch (error) {
    console.error('Failed to open side panel:', error);
  }
}

async function downloadFile(data, filename, mimeType) {
  const blob = new Blob([data], { type: mimeType });
  const url = URL.createObjectURL(blob);

  await chrome.downloads.download({
    url,
    filename,
    saveAs: true,
  });

  // Clean up object URL after a delay
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}

async function getSettings() {
  return new Promise((resolve) => {
    chrome.storage.local.get(['bra_settings', 'bra_keywords', 'bra_locations'], (data) => {
      resolve({
        settings: data.bra_settings || {},
        keywords: data.bra_keywords || [],
        locations: data.bra_locations || [],
      });
    });
  });
}

async function saveSettings(settings) {
  return new Promise((resolve) => {
    chrome.storage.local.set({ bra_settings: settings }, resolve);
  });
}

async function saveActiveJobs() {
  const jobIds = Array.from(activeJobs.keys());
  await chrome.storage.local.set({ bra_active_jobs: jobIds });
}

// Alarm for periodic tasks
chrome.alarms.onAlarm.addListener((alarm) => {
  switch (alarm.name) {
    case 'check-jobs':
      checkActiveJobs();
      break;
    case 'cleanup':
      cleanupOldData();
      break;
  }
});

// Set up periodic alarms
chrome.runtime.onInstalled.addListener(() => {
  chrome.alarms.create('check-jobs', { periodInMinutes: 2 });
  chrome.alarms.create('cleanup', { periodInMinutes: 60 });
});

async function checkActiveJobs() {
  for (const [jobId, jobData] of activeJobs) {
    if (jobData.status === 'running') {
      try {
        const progress = await getJobProgress(jobId);
        activeJobs.set(jobId, { ...jobData, ...progress });

        if (progress.status === 'completed' || progress.status === 'failed' || progress.status === 'stopped') {
          activeJobs.delete(jobId);
          await saveActiveJobs();

          // Notify user
          chrome.notifications.create({
            type: 'basic',
            iconUrl: 'icons/icon48.png',
            title: 'Search Job Complete',
            message: `Job "${jobData.name}" ${progress.status}. Found ${progress.total_results} results.`,
            priority: 2,
          });
        }
      } catch (error) {
        console.error(`Failed to check job ${jobId}:`, error);
      }
    }
  }
}

async function cleanupOldData() {
  // Clean up old notifications, temporary data, etc.
  console.log('Running cleanup...');
}

// Tab management
chrome.tabs.onUpdated.addListener((tabId, changeInfo, tab) => {
  if (changeInfo.status === 'complete' && tab.url) {
    // Could inject content script here if needed
  }
});

// Handle extension icon click
chrome.action.onClicked.addListener(async (tab) => {
  // This is handled by the popup, but we can also open side panel
  await openSidePanel(tab.windowId);
});

// Handle side panel
if (chrome.sidePanel?.onChanged) {
  chrome.sidePanel.onChanged.addListener((options) => {
    sidePanelOpen = options.enabled;
  });
}

// Notification click handler
chrome.notifications.onClicked.addListener((notificationId) => {
  // Open side panel or popup when notification clicked
  openSidePanel();
});

// Keep service worker alive
setInterval(() => {
  // Ping to keep alive
}, 30000);

console.log('Business Research Assistant background script loaded');