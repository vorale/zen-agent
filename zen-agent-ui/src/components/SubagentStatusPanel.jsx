import { useState, useEffect, useRef } from 'react';

const SubagentCard = ({ agent, isDismissing }) => {
  const [elapsed, setElapsed] = useState(agent.elapsed_seconds || 0);
  
  useEffect(() => {
    if (agent.status !== 'running') {
      setElapsed(agent.elapsed_seconds || 0);
    }
  }, [agent.status, agent.elapsed_seconds]);
  
  useEffect(() => {
    if (agent.status !== 'running') return;
    setElapsed(agent.elapsed_seconds || 0);
    const interval = setInterval(() => {
      setElapsed(prev => prev + 1);
    }, 1000);
    return () => clearInterval(interval);
  }, [agent.status, agent.elapsed_seconds]);
  
  const statusConfig = {
    running: { icon: '⏳', bg: 'bg-yellow-100 dark:bg-yellow-900/30', border: 'border-yellow-300 dark:border-yellow-700', text: 'text-yellow-800 dark:text-yellow-200' },
    completed: { icon: '✅', bg: 'bg-green-100 dark:bg-green-900/30', border: 'border-green-300 dark:border-green-700', text: 'text-green-800 dark:text-green-200' },
    error: { icon: '❌', bg: 'bg-red-100 dark:bg-red-900/30', border: 'border-red-300 dark:border-red-700', text: 'text-red-800 dark:text-red-200' }
  };
  
  const config = statusConfig[agent.status] || statusConfig.running;
  
  const formatTime = (seconds) => {
    if (seconds < 60) return `${Math.floor(seconds)}s`;
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}m ${secs}s`;
  };
  
  return (
    <div 
      className={`flex-shrink-0 flex items-center gap-2 px-3 py-1.5 rounded-full border transition-all duration-500 ${config.bg} ${config.border} ${config.text} ${
        isDismissing ? 'opacity-0 scale-75 -translate-y-2' : 'opacity-100 scale-100 translate-y-0'
      }`}
    >
      <span className="text-sm">{config.icon}</span>
      <span className="text-xs font-medium truncate max-w-[120px]" title={agent.agent_id}>
        {agent.agent_id}
      </span>
      <span className="text-xs font-mono opacity-75">
        {formatTime(agent.status === 'running' ? elapsed : agent.elapsed_seconds)}
      </span>
      {agent.status === 'running' && (
        <div className="w-12 h-1 bg-gray-300 dark:bg-gray-600 rounded-full overflow-hidden">
          <div className="h-full bg-yellow-500 dark:bg-yellow-400 rounded-full animate-pulse" style={{ width: '100%' }} />
        </div>
      )}
    </div>
  );
};

const SubagentStatusPanel = ({ subagents = {}, dismissingTasks = new Set() }) => {
  const scrollRef = useRef(null);
  const subagentList = Object.values(subagents);
  const running = subagentList.filter(s => s.status === 'running');
  const completed = subagentList.filter(s => s.status === 'completed');
  const failed = subagentList.filter(s => s.status === 'error');
  
  if (subagentList.length === 0) return null;
  
  const sortedAgents = [...running, ...completed, ...failed];
  
  return (
    <div className="w-full bg-gradient-to-r from-slate-50 to-slate-100 dark:from-gray-800 dark:to-gray-850 border-b border-gray-200 dark:border-gray-700 px-3 py-2">
      <div className="flex items-center gap-3">
        <div className="flex-shrink-0 flex items-center gap-2">
          <span className="text-sm">🤖</span>
          <span className="text-xs font-medium text-gray-600 dark:text-gray-400">Subagents</span>
          {running.length > 0 && (
            <span className="px-1.5 py-0.5 bg-yellow-200 dark:bg-yellow-800 text-yellow-800 dark:text-yellow-200 text-xs rounded-full font-medium">
              {running.length}
            </span>
          )}
        </div>
        
        <div className="h-4 w-px bg-gray-300 dark:bg-gray-600 flex-shrink-0" />
        
        <div 
          ref={scrollRef}
          className="flex-1 flex items-center gap-2 overflow-x-auto scrollbar-thin scrollbar-thumb-gray-300 dark:scrollbar-thumb-gray-600 scrollbar-track-transparent"
          style={{ scrollbarWidth: 'thin' }}
        >
          {sortedAgents.map(agent => (
            <SubagentCard 
              key={agent.task_id}
              agent={agent}
              isDismissing={dismissingTasks.has(agent.task_id)}
            />
          ))}
        </div>
      </div>
    </div>
  );
};

export default SubagentStatusPanel;
