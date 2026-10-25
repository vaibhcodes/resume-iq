import React, { useState } from 'react';
import { Play, Sparkles } from 'lucide-react';
import { DropzoneUploader } from './upload/DropzoneUploader';
import { AnalysisModeSelector } from './upload/AnalysisModeSelector';
import { ParserInspectorDrawer } from './upload/ParserInspectorDrawer';
import type {
  PIIRedactionAudit,
  ContactCompleteness,
  ParsedResume,
} from '../types/audit';

interface UploadTabProps {
  onRunAudit: (options: {
    file?: File;
    text?: string;
    mode: 'GENERAL' | 'TARGET_ROLE' | 'JD_MATCH';
    targetRole?: string;
    jobDescription?: string;
    companyName?: string;
  }) => Promise<void>;
  isLoading: boolean;
  piiAudit?: PIIRedactionAudit;
  contactCompleteness?: ContactCompleteness;
  sampleResumeText: string;
  parsedResume?: ParsedResume;
  layoutWarnings?: string[];
  scrubbedPreview?: string;
}

export const UploadTab: React.FC<UploadTabProps> = ({
  onRunAudit,
  isLoading,
  piiAudit,
  contactCompleteness,
  sampleResumeText,
  parsedResume,
  layoutWarnings = [],
  scrubbedPreview,
}) => {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [useRawText, setUseRawText] = useState<boolean>(false);
  const [rawText, setRawText] = useState<string>(sampleResumeText);
  const [selectedMode, setSelectedMode] = useState<'GENERAL' | 'TARGET_ROLE' | 'JD_MATCH'>('JD_MATCH');
  const [targetRole, setTargetRole] = useState<string>('Data Scientist / AI-ML Engineer');
  const [companyName, setCompanyName] = useState<string>('');
  const [jobDescription, setJobDescription] = useState<string>(
    'Role: Backend / ML Engineer\nRequirements:\n- 4+ years building high-throughput microservices with Python and FastAPI.\n- Production deployment of ML pipelines with Docker and Kubernetes.\n- Demonstrated PostgreSQL optimization and Redis caching.'
  );
  const [isDrawerOpen, setIsDrawerOpen] = useState<boolean>(false);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (useRawText) {
      onRunAudit({
        text: rawText,
        mode: selectedMode,
        targetRole: selectedMode === 'TARGET_ROLE' ? targetRole : undefined,
        jobDescription: selectedMode === 'JD_MATCH' ? jobDescription : undefined,
        companyName: selectedMode === 'JD_MATCH' ? companyName : undefined,
      });
    } else if (selectedFile) {
      onRunAudit({
        file: selectedFile,
        mode: selectedMode,
        targetRole: selectedMode === 'TARGET_ROLE' ? targetRole : undefined,
        jobDescription: selectedMode === 'JD_MATCH' ? jobDescription : undefined,
        companyName: selectedMode === 'JD_MATCH' ? companyName : undefined,
      });
    } else {
      // Fallback to sample text if no file uploaded
      onRunAudit({
        text: sampleResumeText,
        mode: selectedMode,
        targetRole: selectedMode === 'TARGET_ROLE' ? targetRole : undefined,
        jobDescription: selectedMode === 'JD_MATCH' ? jobDescription : undefined,
        companyName: selectedMode === 'JD_MATCH' ? companyName : undefined,
      });
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Banner / Switch to Paste Text */}
      <div className="flex items-center justify-between pb-1">
        <div>
          <h2 className="text-base font-bold text-slate-100 flex items-center space-x-2">
            <Sparkles className="w-4 h-4 text-brand-400" />
            <span>Upload & Audit Configuration</span>
          </h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Configure candidate resume document, set benchmark constraints, and inspect layout hygiene.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setUseRawText(!useRawText)}
          className="text-xs text-brand-400 hover:text-brand-300 font-medium underline underline-offset-4 transition-colors"
        >
          {useRawText ? 'Switch to PDF/DOCX Dropzone' : 'Or Paste Raw Text Directly'}
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Column: Dropzone or Raw Text Input */}
        <div className="lg:col-span-6 space-y-4">
          <div className="audit-card p-6 shadow-xl space-y-4">
            <h3 className="text-xs font-semibold text-slate-300 uppercase tracking-wider">
              1. Candidate Resume Document
            </h3>

            {useRawText ? (
              <div className="space-y-2">
                <textarea
                  rows={13}
                  value={rawText}
                  onChange={(e) => setRawText(e.target.value)}
                  placeholder="Paste complete resume text here..."
                  className="w-full bg-surface-950/80 border border-surface-750 rounded-xl p-3.5 text-xs font-mono text-slate-200 focus:outline-none focus:ring-2 focus:ring-brand-500/50 resize-none selection:bg-brand-500/30"
                />
                <div className="flex justify-between items-center text-[11px] text-slate-500">
                  <span>PII is automatically scrubbed locally before analysis</span>
                  <button
                    type="button"
                    onClick={() => setRawText(sampleResumeText)}
                    className="text-brand-400 hover:underline"
                  >
                    Reset to sample
                  </button>
                </div>
              </div>
            ) : (
              <DropzoneUploader
                selectedFile={selectedFile}
                onFileSelect={setSelectedFile}
                isLoading={isLoading}
              />
            )}
          </div>
        </div>

        {/* Right Column: Analysis Mode Selector & Benchmark */}
        <div className="lg:col-span-6 space-y-4">
          <div className="audit-card p-6 shadow-xl space-y-5 flex flex-col justify-between">
            <AnalysisModeSelector
              selectedMode={selectedMode}
              onSelectMode={setSelectedMode}
              targetRole={targetRole}
              onTargetRoleChange={setTargetRole}
              jobDescription={jobDescription}
              onJobDescriptionChange={setJobDescription}
              companyName={companyName}
              onCompanyNameChange={setCompanyName}
            />

            {/* Launch Audit Button */}
            <button
              type="button"
              onClick={handleSubmit}
              disabled={isLoading || (!selectedFile && !useRawText && !sampleResumeText)}
              className="w-full mt-4 flex items-center justify-center space-x-2 py-3.5 px-4 rounded-xl font-bold text-xs uppercase tracking-wider text-white bg-gradient-to-r from-brand-600 via-brand-500 to-sky-500 hover:from-brand-500 hover:to-sky-400 active:scale-[0.99] disabled:opacity-50 disabled:cursor-not-allowed shadow-lg shadow-brand-500/25 transition-all"
            >
              {isLoading ? (
                <>
                  <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                  <span>Calculating Deterministic Rubric & Auditing...</span>
                </>
              ) : (
                <>
                  <Play className="w-4 h-4 fill-white" />
                  <span>Run Comprehensive Audit</span>
                </>
              )}
            </button>
          </div>
        </div>
      </div>

      {/* Parser Inspector Collapsible Drawer */}
      <ParserInspectorDrawer
        isOpen={isDrawerOpen}
        onToggle={() => setIsDrawerOpen(!isDrawerOpen)}
        parsedResume={parsedResume}
        piiAudit={piiAudit}
        contactCompleteness={contactCompleteness}
        layoutWarnings={layoutWarnings}
        scrubbedPreview={scrubbedPreview}
      />
    </div>
  );
};
