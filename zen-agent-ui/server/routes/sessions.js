/**
 * Session History API Routes
 *
 * Provides S3-based session history reading for claudecodeui.
 * Supports both local file fallback and S3 storage.
 *
 * Storage locations:
 * - S3: s3://{bucket}/jsonl/{session_id}/{agent_id}.jsonl
 * - Local fallback: ~/.zen/projects/{project-name}/{session_id}.jsonl
 */

import express from 'express';
import { S3Client, GetObjectCommand, ListObjectsV2Command } from '@aws-sdk/client-s3';
import { promises as fs } from 'fs';
import fsSync from 'fs';
import readline from 'readline';
import path from 'path';
import os from 'os';

const router = express.Router();

// Initialize S3 client (lazy initialization)
let s3Client = null;

function getS3Client() {
  if (!s3Client && process.env.S3_BUCKET) {
    const config = {
      region: process.env.AWS_REGION || 'us-east-1',
    };

    // Support LocalStack for local development
    if (process.env.AWS_ENDPOINT_URL) {
      config.endpoint = process.env.AWS_ENDPOINT_URL;
      config.forcePathStyle = true;
    }

    s3Client = new S3Client(config);
  }
  return s3Client;
}

/**
 * GET /api/sessions/:sessionId/history
 *
 * Get session history from S3 or local fallback.
 *
 * Query params:
 * - agentId: Agent ID (default: 'main')
 * - projectPath: Project path for local fallback
 */
router.get('/:sessionId/history', async (req, res) => {
  const { sessionId } = req.params;
  const { agentId = 'main', projectPath } = req.query;

  try {
    // Try S3 first if configured
    const s3 = getS3Client();
    const bucket = process.env.S3_BUCKET;

    if (s3 && bucket) {
      try {
        const messages = await readFromS3(bucket, sessionId, agentId);
        return res.json({ success: true, messages, source: 's3' });
      } catch (s3Error) {
        console.log(`S3 read failed for ${sessionId}/${agentId}, falling back to local:`, s3Error.message);
      }
    }

    // Fallback to local file
    if (projectPath) {
      const messages = await readFromLocal(sessionId, projectPath, agentId);
      return res.json({ success: true, messages, source: 'local' });
    }

    res.status(404).json({
      success: false,
      error: 'Session not found',
      message: 'No S3 bucket configured and no projectPath provided for local fallback'
    });

  } catch (error) {
    console.error(`Error reading session history for ${sessionId}:`, error);
    res.status(500).json({ success: false, error: error.message });
  }
});

/**
 * GET /api/sessions/:sessionId/agents
 *
 * List all agents in a session (from S3 JSONL files).
 */
router.get('/:sessionId/agents', async (req, res) => {
  const { sessionId } = req.params;
  const { projectPath } = req.query;

  try {
    const s3 = getS3Client();
    const bucket = process.env.S3_BUCKET;

    if (s3 && bucket) {
      try {
        const agents = await listAgentsFromS3(bucket, sessionId);
        return res.json({ success: true, agents, source: 's3' });
      } catch (s3Error) {
        console.log(`S3 list failed for ${sessionId}, falling back to local:`, s3Error.message);
      }
    }

    // Fallback: return just 'main' for local files
    if (projectPath) {
      const projectName = projectPath.replace(/\//g, '-');
      const sessionFilePath = path.join(os.homedir(), '.zen', 'projects', projectName, `${sessionId}.jsonl`);

      try {
        await fs.access(sessionFilePath);
        return res.json({ success: true, agents: ['main'], source: 'local' });
      } catch {
        return res.json({ success: true, agents: [], source: 'local' });
      }
    }

    res.json({ success: true, agents: [] });

  } catch (error) {
    console.error(`Error listing agents for session ${sessionId}:`, error);
    res.status(500).json({ success: false, error: error.message });
  }
});

/**
 * GET /api/sessions/:sessionId/subagents
 *
 * Get subagent hierarchy for a session.
 */
router.get('/:sessionId/subagents', async (req, res) => {
  const { sessionId } = req.params;

  try {
    const s3 = getS3Client();
    const bucket = process.env.S3_BUCKET;

    if (s3 && bucket) {
      try {
        const agents = await listAgentsFromS3(bucket, sessionId);
        const subagents = agents
          .filter(id => id.startsWith('subagent_'))
          .map(id => {
            // Parse subagent ID: subagent_{name}_{hash}
            const parts = id.split('_');
            const hash = parts.pop();
            const name = parts.slice(1).join('_');
            return { id, name, hash };
          });

        return res.json({ success: true, subagents });
      } catch (s3Error) {
        console.log(`S3 subagent list failed for ${sessionId}:`, s3Error.message);
      }
    }

    // No subagents in local mode (legacy)
    res.json({ success: true, subagents: [] });

  } catch (error) {
    console.error(`Error listing subagents for session ${sessionId}:`, error);
    res.status(500).json({ success: false, error: error.message });
  }
});

// ============ Helper Functions ============

/**
 * Read JSONL from S3
 */
async function readFromS3(bucket, sessionId, agentId) {
  const s3 = getS3Client();
  const key = `jsonl/${sessionId}/${agentId}.jsonl`;

  const command = new GetObjectCommand({
    Bucket: bucket,
    Key: key,
  });

  const response = await s3.send(command);
  const content = await response.Body.transformToString();

  return parseJsonlContent(content);
}

/**
 * List agents from S3 JSONL files
 */
async function listAgentsFromS3(bucket, sessionId) {
  const s3 = getS3Client();
  const prefix = `jsonl/${sessionId}/`;

  const command = new ListObjectsV2Command({
    Bucket: bucket,
    Prefix: prefix,
  });

  const response = await s3.send(command);

  if (!response.Contents) {
    return [];
  }

  return response.Contents
    .map(obj => {
      const key = obj.Key;
      const filename = key.split('/').pop();
      return filename.replace('.jsonl', '');
    })
    .filter(name => name);
}

/**
 * Read JSONL from local file
 */
async function readFromLocal(sessionId, projectPath, agentId) {
  const projectName = projectPath.replace(/\//g, '-');

  // For main agent, use legacy path
  // For subagents, we don't have local storage (they're S3-only in new architecture)
  if (agentId !== 'main') {
    return [];
  }

  const sessionFilePath = path.join(
    os.homedir(),
    '.zen',
    'projects',
    projectName,
    `${sessionId}.jsonl`
  );

  try {
    await fs.access(sessionFilePath);
  } catch {
    return [];
  }

  const messages = [];
  const fileStream = fsSync.createReadStream(sessionFilePath);
  const rl = readline.createInterface({
    input: fileStream,
    crlfDelay: Infinity,
  });

  for await (const line of rl) {
    if (line.trim()) {
      try {
        const entry = JSON.parse(line);
        messages.push(formatMessage(entry));
      } catch {
        // Skip malformed lines
      }
    }
  }

  return messages.filter(m => m !== null);
}

/**
 * Parse JSONL content string
 */
function parseJsonlContent(content) {
  const lines = content.split('\n').filter(line => line.trim());
  const messages = [];

  for (const line of lines) {
    try {
      const entry = JSON.parse(line);
      const formatted = formatMessage(entry);
      if (formatted) {
        messages.push(formatted);
      }
    } catch {
      // Skip malformed lines
    }
  }

  return messages;
}

/**
 * Format a JSONL entry for frontend consumption
 */
function formatMessage(entry) {
  // Skip summary entries
  if (entry.type === 'summary') {
    return null;
  }

  // User messages
  if (entry.type === 'user' && entry.message) {
    return {
      type: 'user',
      timestamp: entry.timestamp,
      sessionId: entry.sessionId,
      agentId: entry.agentId,
      message: entry.message,
      text: entry.text,
    };
  }

  // Assistant messages
  if (entry.type === 'assistant' && entry.message) {
    return {
      type: 'assistant',
      timestamp: entry.timestamp,
      sessionId: entry.sessionId,
      agentId: entry.agentId,
      message: entry.message,
      text: entry.text,
      toolUse: entry.toolUse,
    };
  }

  return null;
}

export default router;
