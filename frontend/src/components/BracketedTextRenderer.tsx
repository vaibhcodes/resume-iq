import React from 'react';

interface BracketPillProps {
  text: string;
  onPlaceholderClick?: (placeholderText: string) => void;
  className?: string;
}

/**
 * Key UX Signature: Whenever an AI suggestion contains [bracketed placeholders],
 * render them in the UI as interactive amber pills with utility class `.placeholder-pill`
 * so the candidate can visually spot and replace every metric placeholder before approving.
 */
export const BracketedTextRenderer: React.FC<BracketPillProps> = ({
  text,
  onPlaceholderClick,
  className = '',
}) => {
  if (!text) return null;

  // Split by brackets e.g. [reduced latency by X%]
  const parts = text.split(/(\[[^\]]+\])/g);

  return (
    <span className={`inline-block leading-relaxed ${className}`}>
      {parts.map((part, index) => {
        const isBracket = part.startsWith('[') && part.endsWith(']');
        if (isBracket) {
          return (
            <span
              key={index}
              onClick={() => onPlaceholderClick && onPlaceholderClick(part)}
              className="placeholder-pill group"
              title="Click to replace placeholder metric"
            >
              <span className="w-1.5 h-1.5 rounded-full bg-amber-400 mr-1.5 animate-pulse inline-block"></span>
              {part}
            </span>
          );
        }
        return <span key={index}>{part}</span>;
      })}
    </span>
  );
};
