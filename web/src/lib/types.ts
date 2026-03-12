export interface OptionImages {
    A?: string;
    B?: string;
    C?: string;
    D?: string;
}

export interface Question {
    batch_id: number;
    index_in_batch: number;
    question_text: string;
    options: {
        A: string;
        B: string;
        C: string;
        D: string;
    };
    correct_answer: string;
    has_diagram: boolean;
    has_formula: boolean;
    is_incomplete?: boolean;
    needs_manual_diagram?: boolean;
    notes?: string;
    mermaid_diagram?: string;
    diagram_image?: string;
    option_images?: OptionImages;
    human_reviewed?: boolean;
}

export type QuizMode = 'full' | '100';

export interface QuizState {
    questions: Question[];
    currentIdx: number;
    answers: Record<string, string>; // questionKey -> selectedOption
    mode: QuizMode;
    startTime: number;
}
