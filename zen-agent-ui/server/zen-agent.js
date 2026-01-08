/**
 * Zen Agent Integration
 *
 * This module provides integration with zen-agent-cli using its HTTP API.
 * It mirrors the interface of claude-sdk.js but uses zen-agent's REST/SSE API.
 *
 * Key features:
 * - Auto-launch zen-agent server per workspace
 * - HTTP API integration with SSE streaming
 * - Session management with abort capability
 * - Options mapping between CLI and API formats
 * - WebSocket message streaming to frontend
 */

import fetch from 'node-fetch';
import { spawn } from 'child_process';
import path from 'path';

// Session tracking: Map of session IDs to active connections
const activeSessions = new Map();

// Server tracking: Map of workspace path to server info
const workspaceServers = new Map();

// Port allocation: track used ports
let nextPort = 8080;
const usedPorts = new Set();

// Default zen-agent server URL (fallback if no workspace-specific server)
const DEFAULT_ZEN_AGENT_URL = process.env.ZEN_AGENT_URL || 'http://127.0.0.1:8080';

// Zen-agent CLI command (can be overridden via env)
const ZEN_CLI_COMMAND = process.env.ZEN_CLI_COMMAND || 'zen-cli';

/**
 * Allocates the next available port for a new server
 * @returns {number} Available port number
 */
function allocatePort() {
  while (usedPorts.has(nextPort)) {
    nextPort++;
  }
  const port = nextPort;
  usedPorts.add(port);
  nextPort++;
  return port;
}

/**
 * Releases a port back to the pool
 * @param {number} port - Port to release
 */
function releasePort(port) {
  usedPorts.delete(port);
}

/**
 * Waits for a server to be ready by polling the health endpoint
 * @param {string} url - Server URL
 * @param {number} maxAttempts - Maximum number of attempts
 * @param {number} delayMs - Delay between attempts in milliseconds
 * @returns {Promise<boolean>} True if server is ready
 */
async function waitForServer(url, maxAttempts = 30, delayMs = 500) {
  for (let i = 0; i < maxAttempts; i++) {
    try {
      const response = await fetch(`${url}/health`, { timeout: 2000 });
      if (response.ok) {
        return true;
      }
    } catch (e) {
      // Server not ready yet
    }
    await new Promise(resolve => setTimeout(resolve, delayMs));
  }
  return false;
}

/**
 * Starts a zen-agent server for a specific workspace
 * @param {string} workspacePath - Absolute path to the workspace
 * @returns {Promise<Object>} Server info with url and process
 */
async function startServerForWorkspace(workspacePath) {
  // Check if server already exists for this workspace
  const existing = workspaceServers.get(workspacePath);
  if (existing && existing.process && !existing.process.killed) {
    // Verify server is still responding
    try {
      const response = await fetch(`${existing.url}/health`, { timeout: 2000 });
      if (response.ok) {
        console.log(`[zen-agent] Reusing existing server for ${workspacePath} at ${existing.url}`);
        return existing;
      }
    } catch (e) {
      // Server not responding, clean up and restart
      console.log(`[zen-agent] Existing server not responding, restarting...`);
      await stopServerForWorkspace(workspacePath);
    }
  }

  const port = allocatePort();
  const url = `http://127.0.0.1:${port}`;

  console.log(`[zen-agent] Starting server for workspace: ${workspacePath}`);
  console.log(`[zen-agent] Command: ${ZEN_CLI_COMMAND} serve --workspace "${workspacePath}" --port ${port}`);

  const serverProcess = spawn(ZEN_CLI_COMMAND, [
    'serve',
    '--workspace', workspacePath,
    '--port', port.toString(),
    '--host', '127.0.0.1'
  ], {
    cwd: workspacePath,
    env: { ...process.env },
    stdio: ['ignore', 'pipe', 'pipe'],
    detached: false
  });

  // Capture stdout/stderr for debugging
  serverProcess.stdout.on('data', (data) => {
    console.log(`[zen-agent:${port}] ${data.toString().trim()}`);
  });

  serverProcess.stderr.on('data', (data) => {
    console.error(`[zen-agent:${port}] ${data.toString().trim()}`);
  });

  serverProcess.on('error', (err) => {
    console.error(`[zen-agent] Failed to start server:`, err);
    releasePort(port);
    workspaceServers.delete(workspacePath);
  });

  serverProcess.on('exit', (code, signal) => {
    console.log(`[zen-agent] Server for ${workspacePath} exited (code: ${code}, signal: ${signal})`);
    releasePort(port);
    workspaceServers.delete(workspacePath);
  });

  const serverInfo = {
    url,
    port,
    process: serverProcess,
    workspacePath,
    startTime: Date.now()
  };

  workspaceServers.set(workspacePath, serverInfo);

  // Wait for server to be ready
  console.log(`[zen-agent] Waiting for server to be ready at ${url}...`);
  const ready = await waitForServer(url);

  if (!ready) {
    console.error(`[zen-agent] Server failed to start within timeout`);
    serverProcess.kill();
    releasePort(port);
    workspaceServers.delete(workspacePath);
    throw new Error(`Zen-agent server failed to start for workspace: ${workspacePath}`);
  }

  console.log(`[zen-agent] Server ready at ${url}`);
  return serverInfo;
}

/**
 * Stops the zen-agent server for a specific workspace
 * @param {string} workspacePath - Absolute path to the workspace
 * @returns {Promise<boolean>} True if server was stopped
 */
async function stopServerForWorkspace(workspacePath) {
  const serverInfo = workspaceServers.get(workspacePath);
  if (!serverInfo) {
    return false;
  }

  console.log(`[zen-agent] Stopping server for ${workspacePath}`);

  if (serverInfo.process && !serverInfo.process.killed) {
    serverInfo.process.kill('SIGTERM');
    
    // Give it a moment to shut down gracefully
    await new Promise(resolve => setTimeout(resolve, 1000));
    
    if (!serverInfo.process.killed) {
      serverInfo.process.kill('SIGKILL');
    }
  }

  releasePort(serverInfo.port);
  workspaceServers.delete(workspacePath);
  return true;
}

/**
 * Gets or starts a server for the given workspace
 * @param {string} workspacePath - Workspace path
 * @returns {Promise<string>} Server URL
 */
async function getServerUrlForWorkspace(workspacePath) {
  if (!workspacePath) {
    console.log(`[zen-agent] No workspace path provided, using default server`);
    return DEFAULT_ZEN_AGENT_URL;
  }

  // Normalize the path
  const normalizedPath = path.resolve(workspacePath);

  const serverInfo = await startServerForWorkspace(normalizedPath);
  return serverInfo.url;
}

/**
 * Maps CLI options to zen-agent API options format
 * @param {Object} options - CLI options
 * @returns {Object} API-compatible options
 */
function mapCliOptionsToAPI(options = {}) {
  const { sessionId, cwd, toolsSettings, permissionMode, model } = options;

  const apiOptions = {};

  // Map working directory
  if (cwd) {
    apiOptions.cwd = cwd;
  }

  // Map permission mode
  if (permissionMode && permissionMode !== 'default') {
    apiOptions.permissionMode = permissionMode;
  }

  // Map model
  if (model) {
    apiOptions.model = model;
  }

  // Map tool settings
  const settings = toolsSettings || {
    allowedTools: [],
    disallowedTools: [],
    skipPermissions: false
  };

  if (settings.skipPermissions) {
    apiOptions.skipPermissions = true;
  }

  if (settings.allowedTools && settings.allowedTools.length > 0) {
    apiOptions.allowedTools = settings.allowedTools;
  }

  if (settings.disallowedTools && settings.disallowedTools.length > 0) {
    apiOptions.disallowedTools = settings.disallowedTools;
  }

  // Map resume session
  if (sessionId) {
    apiOptions.resume = sessionId;
  }

  return apiOptions;
}

/**
 * Adds a session to the active sessions map
 * @param {string} sessionId - Session identifier
 * @param {Object} sessionData - Session data including EventSource
 */
function addSession(sessionId, sessionData) {
  activeSessions.set(sessionId, {
    ...sessionData,
    startTime: Date.now(),
    status: 'active'
  });
}

/**
 * Removes a session from the active sessions map
 * @param {string} sessionId - Session identifier
 */
function removeSession(sessionId) {
  const session = activeSessions.get(sessionId);
  if (session && session.eventSource) {
    session.eventSource.close();
  }
  activeSessions.delete(sessionId);
}

/**
 * Gets a session from the active sessions map
 * @param {string} sessionId - Session identifier
 * @returns {Object|undefined} Session data or undefined
 */
function getSession(sessionId) {
  return activeSessions.get(sessionId);
}

/**
 * Gets all active session IDs
 * @returns {Array<string>} Array of active session IDs
 */
function getAllSessions() {
  return Array.from(activeSessions.keys());
}

/**
 * Extracts token usage from zen-agent response
 * @param {Object} data - Response data with token info
 * @returns {Object|null} Token budget object or null
 */
function extractTokenBudget(data) {
  if (!data || !data.tokens) {
    return null;
  }

  const inputTokens = data.tokens.input_tokens || 0;
  const outputTokens = data.tokens.output_tokens || 0;
  const totalUsed = inputTokens + outputTokens;

  // Use configured context window budget from environment (default 160000)
  const contextWindow = parseInt(process.env.CONTEXT_WINDOW) || 160000;

  return {
    used: totalUsed,
    total: contextWindow
  };
}

/**
 * Creates a new session on zen-agent server
 * @param {string} serverUrl - Server URL
 * @param {string} title - Session title
 * @returns {Promise<Object>} Created session
 */
async function createSession(serverUrl, title = 'New Session') {
  const response = await fetch(`${serverUrl}/session/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title })
  });

  if (!response.ok) {
    throw new Error(`Failed to create session: ${response.statusText}`);
  }

  return response.json();
}

/**
 * Parses SSE events from a buffer and returns parsed events and remaining buffer
 * @param {string} buffer - The buffer containing SSE data
 * @returns {Object} Object with events array and remaining buffer
 */
function parseSSEBuffer(buffer) {
  const events = [];
  
  // Normalize line endings - SSE can use \r\n or \n
  const normalizedBuffer = buffer.replace(/\r\n/g, '\n');
  
  // Find the last complete event boundary (double newline)
  // We need to be careful: only process up to the last \n\n
  const lastEventEnd = normalizedBuffer.lastIndexOf('\n\n');
  
  if (lastEventEnd === -1) {
    // No complete events yet, keep entire buffer
    return { events, remaining: buffer };
  }
  
  // Extract complete events portion and remaining incomplete portion
  const completeSection = normalizedBuffer.substring(0, lastEventEnd);
  const remaining = normalizedBuffer.substring(lastEventEnd + 2); // Skip the \n\n
  
  // Split complete section on double newline
  const eventBlocks = completeSection.split('\n\n');
  
  for (const eventBlock of eventBlocks) {
    const trimmedBlock = eventBlock.trim();
    if (!trimmedBlock) continue;
    
    let eventType = null;
    let eventData = null;
    
    const lines = trimmedBlock.split('\n');
    for (const line of lines) {
      if (line.startsWith('event:')) {
        eventType = line.substring(6).trim();
      } else if (line.startsWith('data:')) {
        // Handle multi-line data by appending
        const dataContent = line.substring(5);
        if (eventData === null) {
          eventData = dataContent;
        } else {
          eventData += '\n' + dataContent;
        }
      }
    }
    
    if (eventType && eventData !== null) {
      events.push({ event: eventType, data: eventData.trim() });
    }
  }
  
  return { events, remaining };
}

/**
 * Executes a zen-agent query using the HTTP API
 * @param {string} command - User prompt/command
 * @param {Object} options - Query options
 * @param {Object} ws - WebSocket connection
 * @returns {Promise<void>}
 */
async function queryZenAgent(command, options = {}, ws) {
  const { sessionId, projectPath, cwd } = options;
  let capturedSessionId = sessionId;
  
  // Determine workspace path from options
  const workspacePath = projectPath || cwd;
  
  // Get or start server for this workspace
  let serverUrl;
  try {
    serverUrl = await getServerUrlForWorkspace(workspacePath);
  } catch (error) {
    console.error('[zen-agent] Failed to get server:', error);
    ws.send({
      type: 'claude-error',
      error: `Failed to start zen-agent server: ${error.message}`
    });
    return;
  }

  try {
    // Map CLI options to API format
    const apiOptions = mapCliOptionsToAPI(options);

    // Create or resume session
    if (!capturedSessionId) {
      console.log('[zen-agent] Creating new session...');
      const session = await createSession(serverUrl, command.substring(0, 50));
      capturedSessionId = session.id;
      
      // Set session ID on writer
      if (ws.setSessionId && typeof ws.setSessionId === 'function') {
        ws.setSessionId(capturedSessionId);
      }

      // Send session-created event
      ws.send({
        type: 'session-created',
        sessionId: capturedSessionId
      });
    }

    console.log(`[zen-agent] Starting query for session: ${capturedSessionId}`);
    console.log(`[zen-agent] Server: ${serverUrl}`);
    console.log(`[zen-agent] Command: ${command}`);

    // Send prompt via POST and receive SSE stream
    const promptUrl = `${serverUrl}/session/${capturedSessionId}/prompt`;
    
    const response = await fetch(promptUrl, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'text/event-stream'
      },
      body: JSON.stringify({
        text: command,
        ...apiOptions
      })
    });

    if (!response.ok) {
      throw new Error(`Prompt request failed: ${response.statusText}`);
    }

    console.log(`[zen-agent] Got response, starting to read stream...`);

    // Track the session
    addSession(capturedSessionId, {
      response,
      serverUrl,
      workspacePath
    });

    // Process SSE stream using proper Node.js stream handling
    let buffer = '';
    
    // Use a promise to handle the stream
    await new Promise((resolve, reject) => {
      response.body.on('data', (chunk) => {
        buffer += chunk.toString();
        
        // Parse complete SSE events from buffer
        const { events, remaining } = parseSSEBuffer(buffer);
        buffer = remaining;
        
        for (const { event: eventType, data: eventData } of events) {
          try {
            const data = JSON.parse(eventData);
            
            // For text events, send delta
            if (eventType === 'text' && data.content) {
              ws.send({
                type: 'claude-response',
                data: {
                  type: 'content_block_delta',
                  delta: {
                    type: 'text_delta',
                    text: data.content
                  }
                }
              });
            }
            
            // For tool_use events, send in claudecodeui expected format
            else if (eventType === 'tool_use' && data.content) {
              ws.send({
                type: 'claude-response',
                data: {
                  content: data.content
                }
              });
            }
            
            // For tool_result events, send in claudecodeui expected format
            else if (eventType === 'tool_result' && data.content) {
              ws.send({
                type: 'claude-response',
                data: {
                  role: 'user',
                  content: data.content
                }
              });
            }

            // Handle completion events
            else if (eventType === 'done') {
              const tokenBudget = extractTokenBudget(data);
              if (tokenBudget) {
                ws.send({
                  type: 'token-budget',
                  data: tokenBudget
                });
              }
              ws.send({
                type: 'claude-response',
                data: {
                  type: 'result',
                  subtype: 'success',
                  status: data.status || 'completed'
                }
              });
            }
            
            // Handle error events
            else if (eventType === 'error') {
              ws.send({
                type: 'claude-response',
                data: {
                  type: 'result',
                  subtype: 'error',
                  error: data.error || 'Unknown error'
                }
              });
            }
            
            // Handle subagent status events
            else if (eventType === 'subagent_status') {
              ws.send({
                type: 'subagent-status',
                data: data
              });
            }
          } catch (parseError) {
            console.error('[zen-agent] Failed to parse SSE data:', parseError, eventData);
          }
        }
      });

      response.body.on('end', () => {
        console.log(`[zen-agent] Stream ended`);
        resolve();
      });

      response.body.on('error', (err) => {
        console.error(`[zen-agent] Stream error:`, err);
        reject(err);
      });
    });

    // Clean up session on completion
    removeSession(capturedSessionId);

    // Send completion event
    console.log('[zen-agent] Streaming complete');
    ws.send({
      type: 'claude-complete',
      sessionId: capturedSessionId,
      exitCode: 0,
      isNewSession: !sessionId && !!command
    });

  } catch (error) {
    console.error('[zen-agent] Query error:', error);

    // Clean up session on error
    if (capturedSessionId) {
      removeSession(capturedSessionId);
    }

    // Send error to WebSocket
    ws.send({
      type: 'claude-error',
      error: error.message
    });

    throw error;
  }
}

/**
 * Aborts an active zen-agent session
 * @param {string} sessionId - Session identifier
 * @returns {Promise<boolean>} True if session was aborted, false if not found
 */
async function abortZenAgentSession(sessionId) {
  const session = getSession(sessionId);

  if (!session) {
    console.log(`Zen-agent session ${sessionId} not found`);
    return false;
  }

  try {
    console.log(`Aborting zen-agent session: ${sessionId}`);

    // Call abort endpoint
    const serverUrl = session.serverUrl || DEFAULT_ZEN_AGENT_URL;
    const response = await fetch(`${serverUrl}/session/${sessionId}/abort`, {
      method: 'POST'
    });

    if (!response.ok) {
      console.error(`Failed to abort session: ${response.statusText}`);
    }

    // Update session status
    session.status = 'aborted';

    // Clean up session
    removeSession(sessionId);

    return true;
  } catch (error) {
    console.error(`Error aborting zen-agent session ${sessionId}:`, error);
    return false;
  }
}

/**
 * Checks if a zen-agent session is currently active
 * @param {string} sessionId - Session identifier
 * @returns {boolean} True if session is active
 */
function isZenAgentSessionActive(sessionId) {
  const session = getSession(sessionId);
  return session && session.status === 'active';
}

/**
 * Gets all active zen-agent session IDs
 * @returns {Array<string>} Array of active session IDs
 */
function getActiveZenAgentSessions() {
  return getAllSessions();
}

/**
 * Gets info about all running zen-agent servers
 * @returns {Array<Object>} Array of server info objects
 */
function getRunningServers() {
  return Array.from(workspaceServers.entries()).map(([workspace, info]) => ({
    workspace,
    url: info.url,
    port: info.port,
    startTime: info.startTime,
    running: info.process && !info.process.killed
  }));
}

/**
 * Stops all running zen-agent servers
 * @returns {Promise<void>}
 */
async function stopAllServers() {
  const workspaces = Array.from(workspaceServers.keys());
  for (const workspace of workspaces) {
    await stopServerForWorkspace(workspace);
  }
}

// Export public API
export {
  queryZenAgent,
  abortZenAgentSession,
  isZenAgentSessionActive,
  getActiveZenAgentSessions,
  startServerForWorkspace,
  stopServerForWorkspace,
  getServerUrlForWorkspace,
  getRunningServers,
  stopAllServers
};
