export type Status = "met" | "related" | "missing";
export type Importance = "must_have" | "nice_to_have";

export interface ResumeProfile {
  name: string;
  headline: string;
  location: string;
  total_experience: string;
  summary: string;
  skills: string[];
  skill_groups: { category: string; skills: string[] }[];
  experience: {
    company: string;
    role: string;
    location: string;
    duration: string;
    description: string;
    bullets: string[];
    sub_projects: { name: string; stack: string; bullets: string[] }[];
  }[];
  projects: { name: string; stack: string; bullets: string[] }[];
  education: { institution: string; degree: string; location: string; grade: string; period: string }[];
  certifications: string[];
  languages: string[];
  other_sections: { title: string; items: string[] }[];
}

export interface Resume {
  uploaded_at: string;
  source: string;
  profile: ResumeProfile;
  markdown?: string;
  jobs_reanalysed?: number;
  jobs_failed?: number;
}

export interface JobSummary {
  id: string;
  number: number;
  company: string;
  role: string;
  source: string;
  created_at: string;
  score: number | null;
  label: string | null;
  counts: Record<Status, number> | null;
  analysis_error: string | null;
}

export interface RequirementResult {
  number: number;
  requirement: string;
  importance: Importance;
  status: Status;
  evidence: string;
  explanation: string;
  evidence_verified: boolean;
}

export interface JobDetail extends JobSummary {
  extraction: {
    company: string;
    role: string;
    location: string;
    experience_required: string;
    summary: string;
    responsibilities: string[];
    requirements: { text: string; importance: Importance }[];
  };
  analysis: {
    score: number | null;
    label: string;
    counts: Record<Status, number>;
    missing_must_have: string[];
    candidate_experience: string;
    requirements: RequirementResult[];
    strengths: string[];
    gaps: string[];
    resume_tips: string[];
    interview_prep: string[];
    summary: string;
  } | null;
  markdown: string;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  intent?: string;
  jobsUsed?: { id: string; number: number; title: string }[];
  error?: boolean;
}
