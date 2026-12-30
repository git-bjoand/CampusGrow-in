from typing import Literal

from pydantic import BaseModel, Field

ActorRole = Literal["guest", "student", "lecturer", "stakeholder", "admin"]
AgentToolName = Literal[
    "search_competitions",
    "search_jobs",
    "analyze_skill_gap",
    "search_lecturers",
    "search_students",
    "propose_profile_update",
]
ChatHistoryRole = Literal["user", "assistant"]


class PortfolioLink(BaseModel):
    title: str
    url: str


class StudentProfilePatch(BaseModel):
    interests: list[str] | None = None
    skills: list[str] | None = None
    experiences: str | None = None
    portfolio_links: list[PortfolioLink] | None = None
    certificates: list[dict] | None = None
    public_contact: str | None = None
    open_to_discovery: bool | None = None


class ChatHistoryItem(BaseModel):
    role: ChatHistoryRole
    content: str


class ChatRequest(BaseModel):
    message: str
    history: list[ChatHistoryItem] | None = None


class AgentStep(BaseModel):
    step: int
    tool: AgentToolName
    summary: str


class ChatCompetitionItem(BaseModel):
    type: Literal["competition"]
    id: str
    title: str
    organizer: str
    summary: str
    deadline_at: str
    deadline_label: str
    team_mode_label: str
    fee_text: str
    registration_url: str


class ChatJobItem(BaseModel):
    type: Literal["job"]
    id: str
    title: str
    company: str
    kind: Literal["job", "internship"]
    work_mode: Literal["onsite", "remote", "hybrid"]
    platform_origin: str
    duration_or_location: str
    application_url: str


class ChatStudentItem(BaseModel):
    type: Literal["student"]
    id: str
    name: str
    study_program: str
    semester: int
    skills: list[str]
    experiences: str | None = None
    portfolio_links: list[PortfolioLink] | None = None
    public_contact: str | None = None


class ChatLecturerItem(BaseModel):
    type: Literal["lecturer"]
    id: str
    name: str
    faculty: str
    expertise: list[str]
    experiences: str | None = None
    public_contact: str | None = None
    open_to_supervision: Literal[True]


ChatItem = ChatCompetitionItem | ChatJobItem | ChatStudentItem | ChatLecturerItem


class LearningRecommendation(BaseModel):
    skill: str
    reason: str
    suggestion: str


class PendingAction(BaseModel):
    id: str
    action_type: Literal["update_profile"]
    title: str
    summary: str
    proposed_payload: StudentProfilePatch
    status: Literal["pending", "approved", "rejected", "expired"]


class ChatResponse(BaseModel):
    answer: str
    steps: list[AgentStep]
    items: list[ChatItem]
    learning_recommendations: list[LearningRecommendation]
    pending_action: PendingAction | None = None


class ActorContext(BaseModel):
    role: ActorRole
    user_id: str | None = None
    full_name: str | None = None
    study_program: str | None = None
    semester: int | None = None
    skills: list[str] = Field(default_factory=list)
    interests: list[str] = Field(default_factory=list)
    expertise: list[str] = Field(default_factory=list)
    profile_summary: str | None = None


class PromptContext(BaseModel):
    campus_name: str
    campus_aliases: str
    current_date_wib: str
    actor_role: ActorRole
    tone_profile: str
    actor_profile_context: str
    conversation_capabilities: str
    allowed_tools_spec: str
    privacy_guardrails: str
    indexed_db_scope: str
    response_contract: str


class LLMSynthesisOutput(BaseModel):
    answer: str
    selected_item_ids: list[str] = Field(default_factory=list)
    learning_recommendations: list[LearningRecommendation] = Field(default_factory=list)
