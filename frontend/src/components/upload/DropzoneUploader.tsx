import React, { useState, useRef, useEffect } from 'react';
import {
  Upload,
  FileText,
  CheckCircle2,
  X,
  FileCheck2,
  Clock,
  Shield,
  Layers,
} from 'lucide-react';

interface DropzoneUploaderProps {
  selectedFile: File | null;
  onFileSelect: (file: File | null) => void;
  isLoading: boolean;
}

export const DropzoneUploader: React.FC<DropzoneUploaderProps> = ({
  selectedFile,
  onFileSelect,
  isLoading,
}) => {
  const [isDragOver, setIsDragOver] = useState(false);
  const [progressStep, setProgressStep] = useState<number>(0);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Simulated multi-step progress indicator during parsing
  useEffect(() => {
    let timer1: ReturnType<typeof setTimeout>;
    let timer2: ReturnType<typeof setTimeout>;
    let timer3: ReturnType<typeof setTimeout>;

    if (isLoading) {
      setProgressStep(1); // Extracting Layout Blocks
      timer1 = setTimeout(() => {
        setProgressStep(2); // Scrubbing Local PII
      }, 900);
      timer2 = setTimeout(() => {
        setProgressStep(3); // Segmenting Sections
      }, 1900);
    } else {
      timer3 = setTimeout(() => {
        setProgressStep(0);
      }, 400);
    }

    return () => {
      clearTimeout(timer1);
      clearTimeout(timer2);
      clearTimeout(timer3);
    };
  }, [isLoading]);

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragOver(true);
  };

  const handleDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragOver(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragOver(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      const file = e.dataTransfer.files[0];
      if (isValidFileType(file)) {
        onFileSelect(file);
      }
    }
  };

  const isValidFileType = (file: File) => {
    const validExtensions = ['.pdf', '.docx', '.txt'];
    return validExtensions.some((ext) => file.name.toLowerCase().endsWith(ext));
  };

  const steps = [
    { id: 1, label: 'Extracting Layout Blocks', icon: FileCheck2 },
    { id: 2, label: 'Scrubbing Local PII', icon: Shield },
    { id: 3, label: 'Segmenting Sections', icon: Layers },
  ];

  return (
    <div className="space-y-4">
      {/* Interactive Dropzone */}
      <div
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        onClick={() => !isLoading && fileInputRef.current?.click()}
        className={`relative border-2 border-dashed rounded-2xl p-7 text-center transition-all duration-200 cursor-pointer ${
          isDragOver
            ? 'border-brand-500 bg-brand-500/10 scale-[1.01]'
            : 'border-surface-700 hover:border-brand-500 bg-surface-950/40 hover:bg-surface-900/40'
        } ${isLoading ? 'opacity-80 pointer-events-none' : ''}`}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,.docx,.txt"
          onChange={(e) => {
            if (e.target.files && e.target.files[0]) {
              onFileSelect(e.target.files[0]);
            }
          }}
          className="hidden"
        />

        <div className="flex flex-col items-center">
          <div
            className={`w-14 h-14 rounded-2xl flex items-center justify-center mb-3 transition-transform ${
              isDragOver
                ? 'bg-brand-500/20 text-brand-400 scale-110'
                : 'bg-brand-500/10 text-brand-400 group-hover:scale-105'
            }`}
          >
            <Upload className="w-7 h-7" />
          </div>

          <h4 className="text-sm font-semibold text-slate-100">
            Drag & drop your resume file here, or{' '}
            <span className="text-brand-400 underline decoration-brand-500/40 underline-offset-2">
              browse files
            </span>
          </h4>
          <p className="text-xs text-slate-400 mt-1 max-w-sm">
            Deterministic ATS parser extracts layout blocks, detects multi-column splits, and un-nests tables.
          </p>

          {/* File format badges */}
          <div className="flex items-center space-x-2 mt-4">
            <span className="px-2 py-0.5 rounded-md text-[10px] font-mono font-semibold bg-rose-500/10 text-rose-300 border border-rose-500/20">
              PDF
            </span>
            <span className="px-2 py-0.5 rounded-md text-[10px] font-mono font-semibold bg-blue-500/10 text-blue-300 border border-blue-500/20">
              DOCX
            </span>
            <span className="px-2 py-0.5 rounded-md text-[10px] font-mono font-semibold bg-slate-500/10 text-slate-300 border border-slate-500/20">
              TXT
            </span>
            <span className="text-[11px] text-slate-500">• Max 10MB</span>
          </div>
        </div>
      </div>

      {/* Selected File Card */}
      {selectedFile && !isLoading && (
        <div className="bg-surface-900/90 border border-surface-800 rounded-xl p-3.5 flex items-center justify-between shadow-md">
          <div className="flex items-center space-x-3 truncate mr-3">
            <div className="w-9 h-9 rounded-lg bg-emerald-500/10 text-emerald-400 flex items-center justify-center flex-shrink-0">
              <FileText className="w-5 h-5" />
            </div>
            <div className="truncate">
              <p className="text-xs font-semibold text-slate-200 truncate flex items-center space-x-1.5">
                <span>{selectedFile.name}</span>
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 flex-shrink-0" />
              </p>
              <p className="text-[11px] text-slate-400 font-mono mt-0.5">
                {(selectedFile.size / 1024).toFixed(1)} KB • Ready for deterministic audit
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              onFileSelect(null);
            }}
            className="p-1.5 text-slate-400 hover:text-rose-400 hover:bg-surface-800 rounded-lg transition-colors"
            title="Remove file"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Multi-step Parsing Progress Indicator */}
      {isLoading && (
        <div className="bg-surface-900/90 border border-brand-500/30 rounded-xl p-4 space-y-3 shadow-lg">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-brand-300 flex items-center space-x-1.5">
              <Clock className="w-3.5 h-3.5 animate-spin" />
              <span>Analyzing Document Structure</span>
            </span>
            <span className="text-[11px] font-mono text-slate-400">
              Step {progressStep} of 3
            </span>
          </div>

          {/* Stepper visualization */}
          <div className="grid grid-cols-3 gap-2">
            {steps.map((s) => {
              const Icon = s.icon;
              const isDone = progressStep > s.id;
              const isCurrent = progressStep === s.id;

              return (
                <div
                  key={s.id}
                  className={`flex items-center space-x-1.5 p-2 rounded-lg text-[11px] border transition-all ${
                    isDone
                      ? 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30'
                      : isCurrent
                      ? 'bg-brand-500/20 text-brand-300 border-brand-500/40 ring-1 ring-brand-500/30'
                      : 'bg-surface-950/60 text-slate-500 border-surface-800'
                  }`}
                >
                  <Icon className="w-3.5 h-3.5 flex-shrink-0" />
                  <span className="truncate">{s.label}</span>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
};
