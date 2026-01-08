import React from 'react';

const ZenAgentLogo = ({ className = "w-6 h-6" }) => {
  return (
    <svg 
      className={className} 
      viewBox="0 0 24 24" 
      fill="none" 
      xmlns="http://www.w3.org/2000/svg"
    >
      {/* Zen circle (enso) with agent symbol */}
      <circle 
        cx="12" 
        cy="12" 
        r="10" 
        stroke="currentColor" 
        strokeWidth="2" 
        fill="none"
        className="text-emerald-500"
      />
      {/* Inner zen symbol - stylized "Z" */}
      <path 
        d="M8 8h8M8 8l8 8M8 16h8" 
        stroke="currentColor" 
        strokeWidth="2" 
        strokeLinecap="round" 
        strokeLinejoin="round"
        className="text-emerald-600"
      />
      {/* Small dot representing mindfulness/focus */}
      <circle 
        cx="12" 
        cy="12" 
        r="1.5" 
        fill="currentColor"
        className="text-emerald-400"
      />
    </svg>
  );
};

export default ZenAgentLogo;
