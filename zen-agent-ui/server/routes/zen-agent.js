import express from 'express';
import fetch from 'node-fetch';
import { S3Client, GetObjectCommand, ListObjectsV2Command } from '@aws-sdk/client-s3';
import { getZenAgentSessions, getZenAgentSessionMessages, deleteZenAgentSession } from '../projects.js';
import { getServerUrlForWorkspace } from '../zen-agent.js';

const router = express.Router();

// Initialize S3 client (lazy initialization)
let s3Client = null;

function getS3Client() {
  if (!s3Client && process.env.S3_BUCKET) {
    const config = {
      region: process.env.AWS_REGION || 'us-east-1',
    };
    if (process.env.AWS_ENDPOINT_URL) {
      config.endpoint = process.env.AWS_ENDPOINT_URL;
      config.forcePathStyle = true;
    }
    s3Client = new S3Client(config);
  }
  return s3Client;
}

/**
 * Read session messages from S3 JSONL
 */
async function readMessagesFromS3(sessionId, agentId = 'main') {
  const s3 = getS3Client();
  const bucket = process.env.S3_BUCKET;
  
  if (!s3 || !bucket) return null;
  
  try {
    const key = `jsonl/${sessionId}/${agentId}.jsonl`;
    const command = new GetObjectCommand({ Bucket: bucket, Key: key });
    const response = await s3.send(command);
    const content = await response.Body.transformToString();
    
    const messages = content
      .split('\n')
      .filter(line => line.trim())
      .map(line => {
        try {
          const entry = JSON.parse(line);
          if (entry.type === 'summary') return null;
          return {
            type: entry.type,
            timestamp: entry.timestamp,
            sessionId: entry.sessionId,
            agentId: entry.agentId,
            message: entry.message,
            text: entry.text,
            toolUse: entry.toolUse,
          };
        } catch { return null; }
      })
      .filter(m => m !== null);
    
    return messages;
  } catch (err) {
    if (err.name === 'NoSuchKey') return null;
    console.log(`S3 read failed for ${sessionId}/${agentId}:`, err.message);
    return null;
  }
}

router.get('/sessions', async (req, res) => {
  try {
    const { projectPath } = req.query;

    if (!projectPath) {
      return res.status(400).json({ success: false, error: 'projectPath query parameter required' });
    }

    const sessions = await getZenAgentSessions(projectPath);
    res.json({ success: true, sessions });
  } catch (error) {
    console.error('Error fetching Zen Agent sessions:', error);
    res.status(500).json({ success: false, error: error.message });
  }
});

router.get('/sessions/:sessionId/messages', async (req, res) => {
  try {
    const { sessionId } = req.params;
    const { projectPath, limit, offset, agentId = 'main' } = req.query;

    if (!projectPath) {
      return res.status(400).json({ success: false, error: 'projectPath query parameter required' });
    }

    // Try S3 first if configured
    const s3Messages = await readMessagesFromS3(sessionId, agentId);
    if (s3Messages !== null) {
      // Apply pagination if requested
      let messages = s3Messages;
      const total = messages.length;
      
      if (limit) {
        const start = offset ? parseInt(offset, 10) : 0;
        const end = start + parseInt(limit, 10);
        messages = messages.slice(start, end);
      }
      
      return res.json({ 
        success: true, 
        messages, 
        total,
        source: 's3',
        hasMore: limit ? (parseInt(offset || 0, 10) + messages.length) < total : false
      });
    }

    // Fallback to local file
    const result = await getZenAgentSessionMessages(
      sessionId,
      projectPath,
      limit ? parseInt(limit, 10) : null,
      offset ? parseInt(offset, 10) : 0
    );

    res.json({ success: true, ...result, source: 'local' });
  } catch (error) {
    console.error('Error fetching Zen Agent session messages:', error);
    res.status(500).json({ success: false, error: error.message });
  }
});

router.delete('/sessions/:sessionId', async (req, res) => {
  try {
    const { sessionId } = req.params;
    const { projectPath } = req.query;

    if (!projectPath) {
      return res.status(400).json({ success: false, error: 'projectPath query parameter required' });
    }

    await deleteZenAgentSession(sessionId, projectPath);
    res.json({ success: true });
  } catch (error) {
    console.error(`Error deleting Zen Agent session ${req.params.sessionId}:`, error);
    res.status(500).json({ success: false, error: error.message });
  }
});

/**
 * GET /sessions/:sessionId/agents
 * List all agents (main + subagents) in a session from S3
 */
router.get('/sessions/:sessionId/agents', async (req, res) => {
  try {
    const { sessionId } = req.params;
    const s3 = getS3Client();
    const bucket = process.env.S3_BUCKET;

    if (s3 && bucket) {
      try {
        const command = new ListObjectsV2Command({
          Bucket: bucket,
          Prefix: `jsonl/${sessionId}/`,
        });
        const response = await s3.send(command);
        
        const agents = (response.Contents || [])
          .map(obj => obj.Key.split('/').pop().replace('.jsonl', ''))
          .filter(name => name);
        
        return res.json({ success: true, agents, source: 's3' });
      } catch (err) {
        console.log(`S3 list agents failed for ${sessionId}:`, err.message);
      }
    }

    // Fallback: only main agent for local files
    res.json({ success: true, agents: ['main'], source: 'local' });
  } catch (error) {
    console.error(`Error listing agents for session ${req.params.sessionId}:`, error);
    res.status(500).json({ success: false, error: error.message });
  }
});

router.get('/async/tasks', async (req, res) => {
  try {
    const { projectPath } = req.query;

    if (!projectPath) {
      return res.status(400).json({ success: false, error: 'projectPath query parameter required' });
    }

    const serverUrl = await getServerUrlForWorkspace(projectPath);
    const response = await fetch(`${serverUrl}/subagent/async/tasks`);
    
    if (!response.ok) {
      throw new Error(`Zen-agent server returned ${response.status}`);
    }

    const data = await response.json();
    res.json({ success: true, ...data });
  } catch (error) {
    console.error('Error fetching async tasks:', error);
    res.status(500).json({ 
      success: false, 
      error: error.message,
      tasks: [],
      summary: { running: 0, completed: 0, failed: 0 }
    });
  }
});

export default router;
