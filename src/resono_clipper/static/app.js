const $ = (selector) => document.querySelector(selector);

const form = $("#project-form");
const videoInput = $("#video");
const fileName = $("#file-name");
const prepareButton = $("#prepare-button");
const homeView = $("#home-view");
const startPanel = $("#start-panel");
const showNewProject = $("#show-new-project");
const cancelNewProject = $("#cancel-new-project");
const projectList = $("#project-list");
const projectCount = $("#project-count");
const homeStatusPanel = $("#home-status-panel");
const homeStatusMessage = $("#home-status-message");
const workspace = $("#workspace");
const backToProjects = $("#back-to-projects");
const projectName = $("#project-name");
const projectSubtitle = $("#project-subtitle");
const projectState = $("#project-state");
const cancelOperation = $("#cancel-operation");
const stepPlan = $("#step-plan");
const stepReview = $("#step-review");
const stepCreate = $("#step-create");
const stepResults = $("#step-results");
const presentationMode = $("#presentation-mode");
const statusPanel = $("#status-panel");
const statusMessage = $("#status-message");
const planView = $("#plan-view");
const planStatus = $("#plan-status");
const interviewMessages = $("#interview-messages");
const interviewForm = $("#interview-form");
const interviewMessage = $("#interview-message");
const sendInterview = $("#send-interview");
const planningResearch = $("#planning-research");
const strategyBrief = $("#strategy-brief");
const planningSources = $("#planning-sources");
const analysisExplainer = $("#analysis-explainer");
const analysisButton = $("#analysis-button");
const openSourceMoments = $("#open-source-moments");
const reviewView = $("#review-view");
const reviewCounter = $("#review-counter");
const reviewCard = $("#review-card");
const previousClip = $("#previous-clip");
const nextClip = $("#next-clip");
const reviewSummary = $("#review-summary");
const phaseTwoView = $("#phase-two-view");
const createView = $("#create-view");
const resultsView = $("#results-view");
const draftDetailView = $("#draft-detail-view");
const backToReview = $("#back-to-review");
const backToCreate = $("#back-to-create");
const backToResults = $("#back-to-results");
const draftDetailTitle = $("#draft-detail-title");
const creationPlanSummary = $("#creation-plan-summary");
const phaseTwoCandidate = $("#phase-two-candidate");
const phaseTwoPlayer = $("#phase-two-player");
const originalPlayer = $("#original-player");
const clipRange = $("#clip-range");
const creativeDirectionForm = $("#creative-direction-form");
const creativeAudience = $("#creative-audience");
const enableNarration = $("#enable-narration");
const enableText = $("#enable-text");
const narrationDirectionField = $("#narration-direction-field");
const narrationDirection = $("#narration-direction");
const textDirectionField = $("#text-direction-field");
const textDirection = $("#text-direction");
const directionStatus = $("#direction-status");
const narrationPanel = $("#narration-panel");
const narrationDisclosure = $("#narration-disclosure");
const createNarration = $("#create-narration");
const narrationVoice = $("#narration-voice");
const narrationStyle = $("#narration-style");
const narrationResearch = $("#narration-research");
const individualDirection = $("#individual-direction");
const narrationResult = $("#narration-result");
const projectResults = $("#project-results");
const fineTunePanel = $("#fine-tune-panel");
const phaseTwoAnchor = $("#phase-two-anchor");
const markPhaseTwoMoment = $("#mark-phase-two-moment");
const markOriginalMoment = $("#mark-original-moment");
const phaseTwoNoteForm = $("#phase-two-note-form");
const phaseTwoIntent = $("#phase-two-intent");
const phaseTwoText = $("#phase-two-text");
const savePhaseTwoRequest = $("#save-phase-two-request");
const phaseTwoNotes = $("#phase-two-notes");
const narrationRevisionPanel = $("#narration-revision-panel");
const narrationRevisionDisclosure = $("#narration-revision-disclosure");
const generateRevisedNarration = $("#generate-revised-narration");
const resolutionDisclosure = $("#resolution-disclosure");
const generateImprovedPreview = $("#generate-improved-preview");
const revisionResult = $("#revision-result");

let currentProject = null;
let reviewIndex = 0;
let activeView = "auto";
let phaseTwoCandidateId = null;
let phaseTwoAnchorTime = null;
let editingNoteId = null;
let currentHistory = null;
let pollingTimer = null;
let pollingInFlight = false;
let pollingFailures = 0;
let interviewDocument = null;
let historyByCandidate = new Map();
let loadedDirectionWasOverride = false;
let fineTuneCandidateId = null;
let fineTuneDraftId = null;

videoInput.addEventListener("change", () => {
  const [file] = videoInput.files;
  fileName.textContent = file ? `${file.name} — ${formatBytes(file.size)}` : "No file selected yet.";
});
showNewProject.addEventListener("click", () => showNewProjectPanel());
cancelNewProject.addEventListener("click", () => hideNewProjectPanel());
backToProjects.addEventListener("click", () => showProjectHome());
stepPlan.addEventListener("click", () => goToView("plan"));
stepReview.addEventListener("click", () => goToView("review"));
stepCreate.addEventListener("click", () => goToView("create"));
stepResults.addEventListener("click", () => goToView("results"));
openSourceMoments.addEventListener("click", () => goToView("review"));
presentationMode.addEventListener("click", () => void togglePresentationMode());
previousClip.addEventListener("click", () => { reviewIndex -= 1; renderReview(); });
nextClip.addEventListener("click", () => { reviewIndex += 1; renderReview(); });
backToReview.addEventListener("click", () => goToView("review"));
backToCreate.addEventListener("click", () => goToView("create"));
backToResults.addEventListener("click", () => goToView("results"));
phaseTwoCandidate.addEventListener("change", () => {
  phaseTwoCandidateId = phaseTwoCandidate.value;
  fineTuneDraftId = null;
  resetFineTune();
  void renderPhaseTwo();
});
enableNarration.addEventListener("change", renderDirectionControls);
enableText.addEventListener("change", renderDirectionControls);
narrationVoice.addEventListener("change", () => void loadNarrationDisclosure());
narrationStyle.addEventListener("change", () => void loadNarrationDisclosure());
narrationResearch.addEventListener("change", () => void loadNarrationDisclosure());
markPhaseTwoMoment.addEventListener("click", markCandidateMoment);
markOriginalMoment.addEventListener("click", markOriginalSourceMoment);
generateImprovedPreview.addEventListener("click", () => void startEditorialResolution());
generateRevisedNarration.addEventListener("click", () => void startNarrationRevision());
creativeDirectionForm.addEventListener("submit", (event) => { event.preventDefault(); void createRemainingDrafts(); });
interviewForm.addEventListener("submit", (event) => { event.preventDefault(); void sendInterviewTurn(); });
phaseTwoNoteForm.addEventListener("submit", (event) => { event.preventDefault(); void saveEditorialNote(); });
form.addEventListener("submit", (event) => { event.preventDefault(); void createProject(); });

async function requestJson(url, options = {}) {
  const response = await fetch(url, options);
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.detail || "The local request could not be completed.");
  return payload;
}

async function loadProjectFromUrl() {
  const id = new URLSearchParams(window.location.search).get("project");
  if (!id) {
    showProjectHome({ preserveUrl: true });
    return;
  }
  try {
    const project = await requestJson(`/api/projects/${encodeURIComponent(id)}`);
    displayProject(project, project.error || "");
  } catch (error) {
    showProjectHome({ preserveUrl: true });
    showHomeStatus(error.message || "That saved project is unavailable.", true);
  }
}

function showNewProjectPanel() {
  stopPolling();
  currentProject = null;
  workspace.classList.add("hidden");
  homeView.classList.remove("hidden");
  startPanel.classList.remove("hidden");
  hideHomeStatus();
  history.replaceState({}, "", "/");
  window.setTimeout(() => videoInput.focus(), 0);
}

function hideNewProjectPanel() {
  startPanel.classList.add("hidden");
  form.reset();
  fileName.textContent = "No file selected yet.";
}

function showProjectHome({ preserveUrl = false } = {}) {
  stopPolling();
  currentProject = null;
  workspace.classList.add("hidden");
  homeView.classList.remove("hidden");
  hideNewProjectPanel();
  if (!preserveUrl) history.replaceState({}, "", "/");
  void loadProjectLibrary();
}

async function loadProjectLibrary() {
  projectCount.textContent = "Loading";
  projectList.replaceChildren();
  try {
    const projects = await requestJson("/api/projects");
    projectCount.textContent = `${projects.length} saved`;
    if (!projects.length) {
      const empty = document.createElement("div");
      empty.className = "empty-state";
      empty.textContent = "No saved projects yet. Start with a video you would like to turn into finished videos.";
      projectList.append(empty);
      return;
    }
    for (const project of projects) projectList.append(projectRow(project));
  } catch (error) {
    projectCount.textContent = "Unavailable";
    showHomeStatus(error.message || "Saved projects could not be loaded.", true);
  }
}

function projectRow(project) {
  const row = document.createElement("article");
  row.className = "project-row";
  const copy = document.createElement("div");
  const name = document.createElement("p");
  name.className = "project-name";
  name.textContent = project.display_name || project.source_name;
  const meta = document.createElement("p");
  meta.className = "project-meta";
  meta.textContent = `${projectSummary(project)} · Updated ${formatDate(project.updated_at)}`;
  copy.append(name, meta);
  const state = document.createElement("span");
  state.className = `status-badge ${projectStatusBadge(project.status)}`;
  state.textContent = projectStatusLabel(project.status);
  const open = document.createElement("button");
  open.className = "button-secondary button-small";
  open.type = "button";
  open.textContent = "Open project";
  open.addEventListener("click", () => void openProject(project.id));
  const menu = document.createElement("details");
  menu.className = "project-menu";
  const menuToggle = document.createElement("summary");
  menuToggle.setAttribute("aria-label", `Manage ${project.display_name || project.source_name}`);
  menuToggle.title = "Project actions";
  menuToggle.textContent = "•••";
  const menuItems = document.createElement("div");
  menuItems.className = "project-menu-items";
  const rename = document.createElement("button");
  rename.className = "project-menu-action";
  rename.type = "button";
  rename.textContent = "Rename";
  rename.addEventListener("click", () => void renameProject(project, menu));
  const remove = document.createElement("button");
  remove.className = "project-menu-action project-menu-danger";
  remove.type = "button";
  remove.textContent = "Delete project";
  remove.addEventListener("click", () => void deleteProject(project, menu));
  menuItems.append(rename, remove);
  menu.append(menuToggle, menuItems);
  row.append(copy, state, open, menu);
  return row;
}

async function renameProject(project, menu) {
  menu.open = false;
  const currentName = project.display_name || project.source_name;
  const proposedName = window.prompt("Rename this project", currentName);
  if (proposedName === null) return;
  const name = proposedName.trim().replace(/\s+/g, " ");
  if (!name) {
    showHomeStatus("Project name cannot be blank.", true);
    return;
  }
  try {
    await requestJson(`/api/projects/${encodeURIComponent(project.id)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name }),
    });
    showHomeStatus(`Renamed to “${name}”.`, false);
    await loadProjectLibrary();
  } catch (error) {
    showHomeStatus(error.message || "This project could not be renamed.", true);
  }
}

async function deleteProject(project, menu) {
  menu.open = false;
  const name = project.display_name || project.source_name;
  const confirmed = window.confirm(
    `Delete “${name}”?\n\nThis permanently deletes its local source, drafts, project records, and finished videos. This cannot be undone.`
  );
  if (!confirmed) return;
  try {
    await requestJson(`/api/projects/${encodeURIComponent(project.id)}`, {
      method: "DELETE",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ confirmed: true }),
    });
    showHomeStatus(`Deleted “${name}”.`, false);
    await loadProjectLibrary();
  } catch (error) {
    showHomeStatus(error.message || "This project could not be deleted.", true);
  }
}

async function openProject(projectId) {
  try {
    const project = await requestJson(`/api/projects/${encodeURIComponent(projectId)}`);
    history.pushState({}, "", `/?project=${encodeURIComponent(project.id)}`);
    activeView = "auto";
    displayProject(project, project.error || "");
  } catch (error) {
    showHomeStatus(error.message || "This project could not be opened.", true);
  }
}

async function createProject() {
  const [file] = videoInput.files;
  if (!file) {
    showHomeStatus("Choose a video first.", true);
    return;
  }
  prepareButton.disabled = true;
  prepareButton.textContent = "Preparing your video…";
  try {
    const project = await requestJson("/api/projects", { method: "POST", body: new FormData(form) });
    history.pushState({}, "", `/?project=${encodeURIComponent(project.id)}`);
    activeView = "plan";
    displayProject(project, "Your video is ready. Gemini can help define the outcome before analysis.");
  } catch (error) {
    showHomeStatus(error.message || "Your video could not be prepared.", true);
  } finally {
    prepareButton.disabled = false;
    prepareButton.textContent = "Prepare this video";
  }
}

function displayProject(project, message = "") {
  const projectChanged = currentProject?.id !== project.id;
  currentProject = project;
  if (projectChanged) interviewDocument = null;
  homeView.classList.add("hidden");
  workspace.classList.remove("hidden");
  projectName.textContent = project.display_name || project.source.original_name;
  projectSubtitle.textContent = `${formatDuration(project.source.duration_seconds)} source · ${project.source.has_audio ? "source audio detected" : "no source audio"} · everything is saved locally`;
  renderOperationState(project);
  const previewReady = project.completed_stages.includes("preview");
  if (!previewReady) activeView = "plan";
  else if (activeView === "auto") {
    activeView = project.editorial?.selected_candidate_ids?.length
      ? projectHasDraftState(project) ? "results" : "create"
      : "review";
  } else if (!project.editorial?.selected_candidate_ids?.length && ["create", "results", "draft"].includes(activeView)) {
    activeView = "review";
  }
  statusPanel.classList.add("hidden");
  const hasClipSpecificError = Boolean(project.editorial?.selected_candidate_ids?.length && project.error);
  if (message && !(hasClipSpecificError && message === project.error)) showStatus(message, false);
  renderAnalysis();
  renderViews();
  void loadInterview();
  if (isWorking(project)) startPolling(); else stopPolling();
}

function renderOperationState(project) {
  const { label, className } = operationDisplay(project);
  projectState.className = `operation-state ${className}`;
  projectState.textContent = label;
  const operation = project.active_operation;
  cancelOperation.classList.toggle("hidden", !operation || operation.retryable);
  cancelOperation.disabled = operation?.cancel_requested === true;
  cancelOperation.textContent = operation?.cancel_requested
    ? "Stopping after this step…"
    : "Stop after this step";
}

cancelOperation.addEventListener("click", async () => {
  if (!currentProject?.active_operation || currentProject.active_operation.retryable) return;
  cancelOperation.disabled = true;
  try {
    currentProject = await requestJson(
      `/api/projects/${encodeURIComponent(currentProject.id)}/operation/cancel`,
      { method: "POST" },
    );
    renderOperationState(currentProject);
    showStatus("Stop requested. The current bounded step will finish safely, then the saved work can be retried.", false);
  } catch (error) {
    cancelOperation.disabled = false;
    showStatus(error.message || "The stop request could not be saved.", true);
  }
});

function renderAnalysis() {
  const previewReady = currentProject.completed_stages.includes("preview");
  const transcriptionReady = currentProject.completed_stages.includes("transcription");
  const working = isWorking(currentProject);
  const planReady = interviewDocument?.ready === true;
  analysisButton.classList.toggle("hidden", previewReady);
  openSourceMoments.classList.toggle("hidden", !previewReady);
  analysisButton.disabled = working || !planReady;
  analysisButton.textContent = working
    ? "Analyzing source video…"
    : planReady
      ? "Analyze source video"
      : "Finish planning to analyze";
  analysisExplainer.textContent = transcriptionReady
    ? previewReady
      ? `This source was already analyzed into ${currentProject.candidates.length} suggested moment${currentProject.candidates.length === 1 ? "" : "s"}. Your updated plan is saved and will guide draft creation; it did not replace those source selections.`
      : planReady
        ? "Next, Gemini analyzes a reduced copy to find complete, useful moments. The original stays local."
        : "Answer the planning question first. Analysis becomes available as soon as the saved plan is ready."
    : planReady
      ? "One action checks speech locally, asks Gemini to find source-supported moments, corrects their boundaries, and renders review previews. The page opens Step 2 when they are ready."
      : "Answer the planning question first. Analysis becomes available as soon as the saved plan is ready.";
}

analysisButton.addEventListener("click", async () => {
  if (!currentProject) return;
  if (currentProject.completed_stages.includes("preview")) {
    goToView("review");
    return;
  }
  try {
    const endpoint = currentProject.status === "failed" ? "retry" : "analyze";
    const project = await requestJson(`/api/projects/${encodeURIComponent(currentProject.id)}/${endpoint}`, { method: "POST" });
    displayProject(project, operationDisplay(project).label);
  } catch (error) {
    showStatus(error.message || "The video could not be analyzed.", true);
  }
});

function goToView(view) {
  if (!currentProject) return;
  const previewReady = currentProject.completed_stages.includes("preview");
  const hasSelections = Boolean(currentProject.editorial?.selected_candidate_ids?.length);
  if (view === "review" && !previewReady) return;
  if (["create", "results", "draft"].includes(view) && !hasSelections) return;
  if (view === "results" && !projectHasDraftState(currentProject) && !historyHasDrafts()) return;
  activeView = view;
  if (view !== "draft") {
    fineTuneCandidateId = null;
    resetFineTune();
  }
  renderViews();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function renderViews() {
  const previewReady = currentProject?.completed_stages.includes("preview");
  const hasSelections = Boolean(currentProject?.editorial?.selected_candidate_ids?.length);
  const resultsAvailable = projectHasDraftState(currentProject) || historyHasDrafts();
  const phaseTwoActive = ["create", "results", "draft"].includes(activeView);
  planView.classList.toggle("hidden", activeView !== "plan");
  reviewView.classList.toggle("hidden", !previewReady || activeView !== "review");
  phaseTwoView.classList.toggle("hidden", !previewReady || !phaseTwoActive);
  createView.classList.toggle("hidden", activeView !== "create");
  resultsView.classList.toggle("hidden", activeView !== "results");
  draftDetailView.classList.toggle("hidden", activeView !== "draft");
  renderWorkflowSteps({ previewReady, hasSelections, resultsAvailable });
  if (activeView === "plan") {
    void loadInterview();
    return;
  }
  if (!previewReady) return;
  if (phaseTwoActive) void renderPhaseTwo(); else renderReview();
}

function renderWorkflowSteps({ previewReady, hasSelections, resultsAvailable }) {
  const visibleStep = activeView === "draft" ? "results" : activeView;
  const steps = [
    [stepPlan, "plan", true],
    [stepReview, "review", previewReady],
    [stepCreate, "create", hasSelections],
    [stepResults, "results", resultsAvailable],
  ];
  for (const [button, view, available] of steps) {
    button.disabled = !available;
    button.classList.toggle("is-current", visibleStep === view);
    button.classList.toggle("is-available", available);
    if (visibleStep === view) button.setAttribute("aria-current", "step");
    else button.removeAttribute("aria-current");
  }
}

function renderReview() {
  const candidates = currentProject.candidates;
  if (!candidates.length) {
    reviewCounter.textContent = "No moments found";
    previousClip.disabled = true;
    nextClip.disabled = true;
    reviewCard.replaceChildren();
    reviewSummary.replaceChildren();
    const title = document.createElement("h3");
    title.className = "clip-title";
    title.textContent = "Gemini did not find a complete moment to suggest";
    const copy = document.createElement("p");
    copy.className = "clip-reason";
    copy.textContent = "The source was analyzed successfully, but it did not produce a usable source excerpt for the saved plan.";
    reviewCard.append(title, copy);
    for (const warning of currentProject.warnings || []) {
      const detail = document.createElement("p");
      detail.className = "field-help";
      detail.textContent = warning;
      reviewCard.append(detail);
    }
    const back = document.createElement("button");
    back.type = "button";
    back.className = "button-secondary";
    back.textContent = "Return to plan";
    back.addEventListener("click", () => goToView("plan"));
    reviewSummary.append(back);
    return;
  }
  reviewIndex = Math.max(0, Math.min(reviewIndex, candidates.length - 1));
  const candidate = candidates[reviewIndex];
  reviewCounter.textContent = `Moment ${reviewIndex + 1} of ${candidates.length}`;
  previousClip.disabled = reviewIndex === 0;
  nextClip.disabled = reviewIndex === candidates.length - 1;
  reviewCard.replaceChildren();

  const title = document.createElement("h3");
  title.className = "clip-title";
  title.textContent = candidate.title;
  const time = document.createElement("p");
  time.className = "clip-time";
  time.textContent = `${formatTimestamp(candidate.start)}–${formatTimestamp(candidate.end)} in the original video · ${formatDuration(candidate.end - candidate.start)}`;
  const video = document.createElement("video");
  video.controls = true;
  video.preload = "metadata";
  video.src = mediaUrl(candidate.preview_path);
  const reviewBody = document.createElement("div");
  reviewBody.className = "clip-review-layout";
  const decisionPanel = document.createElement("section");
  decisionPanel.className = "clip-decision-panel";
  const decisionHeading = document.createElement("p");
  decisionHeading.className = "eyebrow";
  decisionHeading.textContent = "Your choice";
  const reason = document.createElement("details");
  const summary = document.createElement("summary");
  summary.textContent = "Why Gemini suggested this moment";
  const reasonText = document.createElement("p");
  reasonText.className = "clip-reason";
  reasonText.textContent = candidate.reason;
  const score = document.createElement("p");
  score.className = "field-help";
  score.textContent = `Selection score: ${candidate.scores.overall}/5. This is a decision aid, not a view prediction.`;
  reason.append(summary, reasonText, score);
  const actions = document.createElement("div");
  actions.className = "review-actions";
  actions.append(
    candidateDecisionButton(candidate, "keep", "Select this moment"),
    candidateDecisionButton(candidate, "reject", "Skip this moment"),
    candidateDecisionButton(candidate, "pending", "Decide later"),
  );
  decisionPanel.append(decisionHeading, actions, reason);
  reviewBody.append(video, decisionPanel);
  reviewCard.append(title, time, reviewBody);

  const selectedForCreative = currentProject.editorial?.selected_candidate_ids?.includes(candidate.id);
  if (!selectedForCreative) reviewCard.append(timingAdjustment(candidate));
  renderReviewSummary();
}

function candidateDecisionButton(candidate, decision, label) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = decision === "keep" ? "button-primary" : decision === "pending" ? "button-ghost" : "button-secondary";
  button.classList.toggle("is-selected", candidate.decision === decision);
  button.setAttribute("aria-pressed", String(candidate.decision === decision));
  button.textContent = candidate.decision === decision ? `${label} ✓` : label;
  button.addEventListener("click", () => void updateCandidate(candidate.id, { decision }));
  return button;
}

function timingAdjustment(candidate) {
  const details = document.createElement("details");
  const summary = document.createElement("summary");
  summary.textContent = "Optional: adjust beginning or end";
  const grid = document.createElement("div");
  grid.className = "timing-form";
  const start = document.createElement("input");
  start.type = "number";
  start.step = "0.01";
  start.value = candidate.start.toFixed(2);
  const end = document.createElement("input");
  end.type = "number";
  end.step = "0.01";
  end.value = candidate.end.toFixed(2);
  const startLabel = labeledControl("Start", start);
  const endLabel = labeledControl("End", end);
  const save = document.createElement("button");
  save.type = "button";
  save.className = "button-secondary";
  save.textContent = "Save timing";
  save.addEventListener("click", () => void updateCandidate(candidate.id, { start: Number(start.value), end: Number(end.value) }));
  grid.append(startLabel, endLabel, save);
  details.append(summary, grid);
  return details;
}

function renderReviewSummary() {
  const kept = currentProject.candidates.filter((candidate) => candidate.decision === "keep");
  const skipped = currentProject.candidates.filter((candidate) => candidate.decision === "reject");
  const pending = currentProject.candidates.length - kept.length - skipped.length;
  reviewSummary.replaceChildren();
  const copy = document.createElement("p");
  copy.textContent = `${kept.length} selected · ${skipped.length} skipped · ${pending} undecided`;
  const actions = document.createElement("div");
  actions.className = "summary-actions";
  if (kept.length) {
    const continueButton = document.createElement("button");
    continueButton.type = "button";
    continueButton.className = "button-primary";
    continueButton.textContent = `Continue with ${kept.length} selected moment${kept.length === 1 ? "" : "s"}`;
    continueButton.addEventListener("click", () => void beginPhaseTwo());
    actions.append(continueButton);
  }
  reviewSummary.append(copy, actions);
}

async function updateCandidate(candidateId, changes) {
  try {
    const project = await requestJson(`/api/projects/${encodeURIComponent(currentProject.id)}/candidates/${encodeURIComponent(candidateId)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(changes),
    });
    displayProject(project, changes.start === undefined ? "Your choice was saved." : "Your preview is rebuilding with the new timing.");
  } catch (error) {
    showStatus(error.message || "Your source-moment choice could not be saved.", true);
  }
}

async function beginPhaseTwo() {
  try {
    const project = await requestJson(`/api/projects/${encodeURIComponent(currentProject.id)}/phase-two`, { method: "POST" });
    activeView = "create";
    phaseTwoCandidateId = project.editorial.selected_candidate_ids[0];
    displayProject(project, "Choose one shared direction, then create drafts for the selected source moments.");
  } catch (error) {
    showStatus(error.message || "Draft setup could not be opened.", true);
  }
}

function currentPhaseTwoCandidate() {
  return currentProject?.candidates.find((candidate) => candidate.id === phaseTwoCandidateId) || null;
}

function remainingDraftIds() {
  const ids = currentProject?.editorial?.selected_candidate_ids || [];
  return ids.filter((id) => {
    const history = historyByCandidate.get(id);
    const version = history?.versions?.at(-1);
    return !(version?.narration_drafts?.length || version?.artifacts?.output_path);
  });
}

function historyHasDrafts() {
  return [...historyByCandidate.values()].some((history) => {
    const version = history?.versions?.at(-1);
    return Boolean(version?.narration_drafts?.length || version?.artifacts?.output_path);
  });
}

function projectHasDraftState(project) {
  if (!project) return false;
  if (project.active_operation?.kind === "drafts") return true;
  if (project.completed_stages?.includes("narration")) return true;
  if (project.candidates?.some((candidate) => candidate.output_path)) return true;
  return (project.draft_queue?.items || []).some((item) => ["creating", "draft_ready", "failed"].includes(item.status));
}

async function renderPhaseTwo() {
  const ids = currentProject.editorial?.selected_candidate_ids || [];
  if (!ids.length) {
    activeView = "review";
    renderViews();
    return;
  }
  if (!ids.includes(phaseTwoCandidateId)) phaseTwoCandidateId = ids[0];
  phaseTwoCandidate.replaceChildren();
  for (const id of ids) {
    const candidate = currentProject.candidates.find((item) => item.id === id);
    const option = document.createElement("option");
    option.value = id;
    option.textContent = candidate.title;
    phaseTwoCandidate.append(option);
  }
  phaseTwoCandidate.value = phaseTwoCandidateId;
  const candidate = currentPhaseTwoCandidate();
  fineTunePanel.classList.toggle("hidden", activeView !== "draft" || fineTuneCandidateId !== candidate.id);
  draftDetailTitle.textContent = candidate?.title || "Review this generated draft";
  if (!phaseTwoPlayer.src.endsWith(`/${candidate.preview_path}`)) phaseTwoPlayer.src = mediaUrl(candidate.preview_path);
  if (!originalPlayer.src.endsWith("/source")) originalPlayer.src = `/media/${encodeURIComponent(currentProject.id)}/source`;
  clipRange.textContent = `${formatDuration(candidate.end - candidate.start)} source moment`;
  await loadCreativeContext();
}

async function loadCreativeContext() {
  const candidate = currentPhaseTwoCandidate();
  if (!candidate) return;
  try {
    const ids = currentProject.editorial?.selected_candidate_ids || [];
    const [history, directionContext, ...allHistories] = await Promise.all([
      requestJson(`/api/projects/${encodeURIComponent(currentProject.id)}/candidates/${encodeURIComponent(candidate.id)}/editorial/notes`),
      requestJson(`/api/projects/${encodeURIComponent(currentProject.id)}/candidates/${encodeURIComponent(candidate.id)}/editorial/direction-context`),
      ...ids.map((id) => requestJson(`/api/projects/${encodeURIComponent(currentProject.id)}/candidates/${encodeURIComponent(id)}/editorial/notes`)),
    ]);
    historyByCandidate = new Map(ids.map((id, index) => [id, allHistories[index]]));
    currentHistory = history;
    loadedDirectionWasOverride = directionContext.is_override === true;
    individualDirection.checked = loadedDirectionWasOverride;
    applyCreativeDirection(directionContext.direction);
    renderCreationPlanSummary();
    renderCreativeHistory(history);
    renderProjectResults();
    await loadNarrationDisclosure();
  } catch (error) {
    showStatus(error.message || "This source moment's saved direction could not be loaded.", true);
  }
}

function applyCreativeDirection(direction) {
  creativeAudience.value = direction.audience || "";
  enableNarration.checked = direction.narration_enabled !== false;
  enableText.checked = direction.text_enabled !== false;
  narrationDirection.value = direction.narration_direction || "";
  textDirection.value = direction.text_direction || "";
  narrationResearch.checked = direction.use_current_research === true;
  directionStatus.textContent = direction.updated_at ? `Saved ${formatDate(direction.updated_at)}` : "Not saved";
  directionStatus.className = `status-badge ${direction.updated_at ? "status-badge-success" : "status-badge-muted"}`;
  renderDirectionControls();
}

function renderDirectionControls() {
  narrationDirectionField.classList.toggle("hidden", !enableNarration.checked);
  textDirectionField.classList.toggle("hidden", !enableText.checked);
  const remaining = remainingDraftIds().length;
  createNarration.disabled = isWorking(currentProject);
  if (isWorking(currentProject)) createNarration.textContent = "Creating video drafts…";
  else if (remaining === 0) createNarration.textContent = "Go to video drafts";
  else if (enableNarration.checked) createNarration.textContent = `Create ${remaining} video draft${remaining === 1 ? "" : "s"}`;
  else createNarration.textContent = `Create ${remaining} visual draft${remaining === 1 ? "" : "s"}`;
}

function creativeDirectionPayload() {
  return {
    audience: creativeAudience.value.trim(),
    narration_enabled: enableNarration.checked,
    text_enabled: enableText.checked,
    narration_direction: narrationDirection.value.trim(),
    text_direction: textDirection.value.trim(),
    use_current_research: narrationResearch.checked,
  };
}

async function saveCreativeDirection({ quiet = false } = {}) {
  const candidate = currentPhaseTwoCandidate();
  const payload = creativeDirectionPayload();
  const useOverride = individualDirection.checked && interviewDocument?.mode === "advanced";
  const url = useOverride
    ? `/api/projects/${encodeURIComponent(currentProject.id)}/candidates/${encodeURIComponent(candidate.id)}/editorial/direction`
    : `/api/projects/${encodeURIComponent(currentProject.id)}/editorial/direction`;
  try {
    const direction = await requestJson(
      url,
      { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) },
    );
    if (!useOverride && loadedDirectionWasOverride) {
      await requestJson(
        `/api/projects/${encodeURIComponent(currentProject.id)}/candidates/${encodeURIComponent(candidate.id)}/editorial/direction`,
        { method: "DELETE" },
      );
    }
    const brief = await requestJson(`/api/projects/${encodeURIComponent(currentProject.id)}/editorial/brief`);
    if (!useOverride && brief.audience !== payload.audience) {
      await requestJson(`/api/projects/${encodeURIComponent(currentProject.id)}/editorial/brief`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...brief, audience: payload.audience }),
      });
    }
    directionStatus.textContent = "Saved locally";
    directionStatus.className = "status-badge status-badge-success";
    loadedDirectionWasOverride = useOverride;
    if (!quiet) showStatus(
      useOverride
        ? "This source moment's override was saved locally. Nothing has been sent to AI yet."
        : "The shared direction was saved locally for every selected moment. Nothing has been sent to AI yet.",
      false,
    );
    return direction;
  } catch (error) {
    directionStatus.textContent = "Could not save";
    directionStatus.className = "status-badge status-badge-warning";
    showStatus(error.message || "Your creative direction could not be saved.", true);
    return null;
  }
}

function narrationPayload() {
  const direction = creativeDirectionPayload();
  return {
    voice: narrationVoice.value,
    delivery_style: narrationStyle.value,
    use_current_research: direction.use_current_research,
    audience: direction.audience,
    extra_direction: direction.narration_direction,
    text_direction: direction.text_enabled
      ? direction.text_direction
      : "Do not add an on-screen text treatment for this draft.",
  };
}

async function loadNarrationDisclosure() {
  const candidate = currentPhaseTwoCandidate();
  if (!candidate || !currentHistory) return;
  if (!enableNarration.checked) {
    narrationDisclosure.textContent = "A visual draft uses your saved precise changes and existing source audio. Add a fine-tune note below before running it.";
    renderDirectionControls();
    return;
  }
  createNarration.disabled = true;
  try {
    const disclosure = await requestJson(
      `/api/projects/${encodeURIComponent(currentProject.id)}/candidates/${encodeURIComponent(candidate.id)}/editorial/narration/disclosure`,
      { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(narrationPayload()) },
    );
    const research = disclosure.use_current_research
      ? " Current web research is enabled for audience and hook guidance."
      : " Current web research is off.";
    narrationDisclosure.textContent = `When you create this draft, Gemini receives bounded, ordered visual windows covering ${formatTimestamp(disclosure.source_start)}–${formatTimestamp(disclosure.source_end)}. It plans a complete variable-length speech and intentional-silence timeline; local tools measure, schedule, and render it for your review. Each new speech segment uses at most ${disclosure.tts_requests_per_speech_segment} voice request per plan attempt, and unchanged accepted audio is reused during correction.${research}`;
    renderDirectionControls();
  } catch (error) {
    narrationDisclosure.textContent = error.message || "Draft creation is not available for this source moment yet.";
  }
}

async function createRemainingDrafts() {
  const remainingIds = remainingDraftIds();
  if (!remainingIds.length) {
    activeView = "results";
    renderViews();
    return;
  }
  if (interviewDocument?.mode !== "advanced") hydrateAssistedDirection();
  const direction = await saveCreativeDirection({ quiet: true });
  if (!direction) return;
  createNarration.disabled = true;
  try {
    const project = await requestJson(
      `/api/projects/${encodeURIComponent(currentProject.id)}/editorial/drafts`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          candidate_ids: remainingIds,
          voice: narrationVoice.value,
          delivery_style: narrationStyle.value,
        }),
      },
    );
    activeView = "results";
    displayProject(
      project,
      `Creating ${remainingIds.length} video draft${remainingIds.length === 1 ? "" : "s"}, one at a time. You can safely leave this page.`,
    );
  } catch (error) {
    showStatus(error.message || "The draft batch could not be started.", true);
    renderDirectionControls();
  }
}

function hydrateAssistedDirection() {
  const brief = interviewDocument?.brief || {};
  if (brief.audience) creativeAudience.value = brief.audience;
  enableNarration.checked = true;
  enableText.checked = true;
  narrationResearch.checked = false;
  individualDirection.checked = false;
  const narrationParts = [
    brief.viewer_outcome ? `Help the viewer: ${brief.viewer_outcome}` : "",
    brief.tone ? `Tone: ${brief.tone}` : "",
    brief.key_points?.length ? `Cover only supported points: ${brief.key_points.join("; ")}` : "",
  ].filter(Boolean);
  const textParts = [
    "Use restrained on-screen text only for the most important supported points.",
    brief.recommended_structure?.length ? `Follow this structure: ${brief.recommended_structure.join(" → ")}` : "",
  ].filter(Boolean);
  if (narrationParts.length) narrationDirection.value = narrationParts.join("\n");
  if (textParts.length) textDirection.value = textParts.join("\n");
  renderDirectionControls();
}

function renderCreationPlanSummary() {
  const brief = interviewDocument?.brief;
  if (!brief) return;
  const parts = [
    brief.outcome_type ? brief.outcome_type.replaceAll("_", " ") : "",
    brief.audience || "",
    brief.duration_guidance || "",
  ].filter(Boolean);
  creationPlanSummary.textContent = parts.length
    ? `Using your saved plan: ${parts.join(" · ")}.`
    : "Your saved project plan supplies the shared direction for every selected moment.";
}

function renderCreativeHistory(history) {
  const notes = history?.notes || [];
  const versions = history?.versions || [];
  phaseTwoNotes.replaceChildren();
  if (!notes.length) {
    const empty = document.createElement("p");
    empty.className = "field-help";
    empty.textContent = "No precise changes saved for this draft.";
    phaseTwoNotes.append(empty);
  } else {
    for (const note of notes) phaseTwoNotes.append(noteCard(note));
  }
  renderVisualDisclosure(notes);
  renderRevisionResult(versions);
  renderNarration(versions);
}

function noteCard(note) {
  const card = document.createElement("article");
  card.className = "saved-request";
  const title = document.createElement("strong");
  title.textContent = intentLabel(note.intent);
  const time = document.createElement("p");
  time.textContent = `At ${formatTimestamp(note.source_time)} in the original video`;
  const text = document.createElement("p");
  text.textContent = note.text || "No additional explanation.";
  const actions = document.createElement("div");
  actions.className = "saved-request-actions";
  const edit = document.createElement("button");
  edit.type = "button";
  edit.className = "button-ghost button-small";
  edit.textContent = "Edit";
  edit.addEventListener("click", () => beginNoteEdit(note));
  const remove = document.createElement("button");
  remove.type = "button";
  remove.className = "button-ghost button-small";
  remove.textContent = "Remove";
  remove.addEventListener("click", () => void deletePhaseTwoNote(note.id));
  actions.append(edit, remove);
  card.append(title, time, text, actions);
  return card;
}

async function renderVisualDisclosure(notes) {
  const readyNotes = notes.filter((note) => note.ready);
  generateImprovedPreview.disabled = !readyNotes.length || isWorking(currentProject);
  narrationRevisionPanel.classList.toggle("hidden", !fineTuneDraftId);
  generateRevisedNarration.disabled = !fineTuneDraftId || !readyNotes.length || isWorking(currentProject);
  if (fineTuneDraftId) {
    narrationRevisionDisclosure.textContent = readyNotes.length
      ? `This makes a new narrated draft from fresh bounded video evidence and ${readyNotes.length} saved change${readyNotes.length === 1 ? "" : "s"}. It preserves the current draft and does not use its old visual summary as evidence.`
      : "Save a precise change first. This creates a new narration draft from fresh bounded video evidence and preserves the current draft.";
  }
  if (!readyNotes.length) {
    resolutionDisclosure.textContent = "Save a precise change first. This route does not create a new AI narration.";
    return;
  }
  const candidate = currentPhaseTwoCandidate();
  if (!candidate) return;
  try {
    const disclosure = await requestJson(
      `/api/projects/${encodeURIComponent(currentProject.id)}/candidates/${encodeURIComponent(candidate.id)}/editorial/disclosure`,
    );
    const ranges = disclosure.windows
      .map((window) => `${formatTimestamp(window.source_start)}–${formatTimestamp(window.source_end)}`)
      .join(", ");
    resolutionDisclosure.textContent = `Gemini will review ${disclosure.window_count} bounded source window${disclosure.window_count === 1 ? "" : "s"} in order (${ranges}) for your ${readyNotes.length} saved change${readyNotes.length === 1 ? "" : "s"}. It will not add AI narration on this route.`;
  } catch (error) {
    resolutionDisclosure.textContent = error.message || "The exact bounded Gemini review windows could not be loaded.";
  }
}

function renderRevisionResult(versions) {
  revisionResult.replaceChildren();
  if (versions.length < 2) return;
  const version = versions[versions.length - 1];
  const heading = document.createElement("h4");
  heading.textContent = "Latest visual draft";
  const summary = document.createElement("p");
  summary.textContent = version.decision_summary;
  revisionResult.append(heading, summary);
  if (version.plan?.action === "needs_user_clarification") {
    const detail = document.createElement("p");
    detail.className = "field-help";
    detail.textContent = version.plan.insufficient_reason || "Gemini needs a more specific change before creating a draft.";
    revisionResult.append(detail);
    return;
  }
  if (version.plan?.action === "approve_as_is") {
    const detail = document.createElement("p");
    detail.className = "field-help";
    detail.textContent = "Gemini recommends keeping the current version. No new visual draft was rendered.";
    revisionResult.append(detail);
    return;
  }
  const video = document.createElement("video");
  video.controls = true;
  video.preload = "metadata";
  video.src = mediaUrl(version.artifacts.preview_path);
  revisionResult.append(video);
  if (version.artifacts.output_path) {
    revisionResult.append(finishedVideoFolderButton());
  } else {
    const approve = document.createElement("button");
    approve.type = "button";
    approve.className = "button-secondary";
    approve.textContent = "Use this visual draft — make a full-quality video";
    approve.disabled = isWorking(currentProject);
    approve.addEventListener("click", () => void startFinalEditorialExport(currentPhaseTwoCandidate().id, version.id));
    revisionResult.append(approve);
  }
}

function renderNarration(versions) {
  narrationResult.replaceChildren();
  const hasDrafts = versions.some((version) => version.narration_drafts?.length);
  narrationPanel.classList.toggle("hidden", !hasDrafts);
  if (!hasDrafts) return;
  const version = versions[versions.length - 1];
  const latestDraft = (version.narration_drafts || []).at(-1);
  for (const draft of latestDraft ? [latestDraft] : []) {
    const card = document.createElement("article");
    card.className = "narration-draft";
    const heading = document.createElement("h4");
    heading.textContent = "Generated video draft";
    const script = document.createElement("p");
    script.className = "narration-script";
    script.textContent = `“${draft.plan.script}”`;
    const details = document.createElement("p");
    details.className = "field-help";
    details.textContent = `${voiceLabel(draft.plan.voice)} · ${formatSeconds(draft.audio_duration_seconds)} · ${draft.plan.delivery_instruction}`;
    const audio = document.createElement("audio");
    audio.controls = true;
    audio.preload = "metadata";
    audio.src = mediaUrl(draft.artifacts.audio_path);
    const video = document.createElement("video");
    video.controls = true;
    video.preload = "metadata";
    video.src = mediaUrl(draft.artifacts.preview_path);
    card.append(heading, script, details, audio, video);
    if (draft.plan.beats?.length) card.append(narrationTimingDetails(draft.plan.beats));
    if (draft.artifacts.correction_record_path) void renderNarrationLearning(currentPhaseTwoCandidate().id, draft.id, card);
    const latestReview = (draft.quality_reviews || []).at(-1);
    if (latestReview) card.append(qualityCard(latestReview));
    if (draft.artifacts.output_path) {
      card.append(finishedVideoFolderButton());
    } else {
      const actions = document.createElement("div");
      actions.className = "direction-actions";
      if (!latestReview) {
        const qualityOptions = document.createElement("details");
        const qualitySummary = document.createElement("summary");
        qualitySummary.textContent = "Optional AI quality check";
        const quality = document.createElement("button");
        quality.type = "button";
        quality.className = "button-ghost button-small";
        quality.textContent = "Run one screenshot review";
        quality.disabled = isWorking(currentProject);
        quality.addEventListener("click", () => void startNarrationQuality(currentPhaseTwoCandidate().id, draft.id));
        qualityOptions.append(qualitySummary, quality);
        card.append(qualityOptions);
      }
      const requestChanges = document.createElement("button");
      requestChanges.type = "button";
      requestChanges.className = "button-secondary";
      requestChanges.textContent = "Request changes";
      requestChanges.addEventListener("click", () => {
        fineTuneCandidateId = currentPhaseTwoCandidate().id;
        fineTuneDraftId = draft.id;
        fineTunePanel.classList.remove("hidden");
        fineTunePanel.open = true;
        fineTunePanel.scrollIntoView({ behavior: "smooth", block: "start" });
      });
      const approve = document.createElement("button");
      approve.type = "button";
      approve.className = "button-primary";
      approve.textContent = "Approve and make full-quality video";
      approve.disabled = isWorking(currentProject);
      approve.addEventListener("click", () => void startNarrationExport(currentPhaseTwoCandidate().id, draft.id));
      actions.append(requestChanges, approve);
      card.append(actions);
    }
    narrationResult.append(card);
  }
}

function narrationTimingDetails(beats) {
  const details = document.createElement("details");
  const summary = document.createElement("summary");
  summary.textContent = "See voice and text timing";
  const list = document.createElement("ul");
  for (const beat of beats) {
    const item = document.createElement("li");
    const treatment = beat.kind === "intentional_silence"
      ? `intentional silence — ${beat.silence_reason}`
      : (beat.caption_text ? `speech — “${beat.caption_text}”` : "speech — no text");
    item.textContent = `${formatTimestamp(beat.source_start)}–${formatTimestamp(beat.source_end)}: ${treatment}`;
    list.append(item);
  }
  details.append(summary, list);
  return details;
}

function qualityCard(review) {
  const card = document.createElement("section");
  card.className = `quality-review quality-${String(review.grade).toLowerCase()}`;
  const title = document.createElement("strong");
  title.textContent = `AI visual review: ${review.grade}${review.ready_for_human_approval ? " — ready for your approval" : " — needs changes"}`;
  const summary = document.createElement("p");
  summary.textContent = review.summary;
  card.append(title, summary);
  if (review.findings?.length) {
    const details = document.createElement("details");
    const detailSummary = document.createElement("summary");
    detailSummary.textContent = "What Gemini found";
    const list = document.createElement("ul");
    for (const finding of review.findings) {
      const item = document.createElement("li");
      item.textContent = `${finding.failure} Next: ${finding.correction_instruction}`;
      list.append(item);
    }
    details.append(detailSummary, list);
    card.append(details);
  }
  return card;
}

async function renderNarrationLearning(candidateId, draftId, card) {
  try {
    const record = await requestJson(`/api/projects/${encodeURIComponent(currentProject.id)}/candidates/${encodeURIComponent(candidateId)}/editorial/narration/${encodeURIComponent(draftId)}/learning`);
    if (!record.available || !record.attempts?.length) return;
    const learning = document.createElement("section");
    learning.className = "quality-review";
    const title = document.createElement("strong");
    title.textContent = "What Gemini learned before rendering";
    const details = document.createElement("details");
    const summary = document.createElement("summary");
    summary.textContent = "See the correction";
    const list = document.createElement("ul");
    for (const attempt of record.attempts) {
      const item = document.createElement("li");
      item.textContent = `${attempt.local_gate_failure} Better instruction: ${attempt.reusable_prompt_instruction || "No reusable instruction was returned."}`;
      list.append(item);
    }
    details.append(summary, list);
    learning.append(title, details);
    card.append(learning);
  } catch {
    // Older valid drafts may not have a learning record.
  }
}

async function saveEditorialNote() {
  const candidate = currentPhaseTwoCandidate();
  if (!candidate) return;
  const anchor = phaseTwoAnchorTime || { candidateTime: 0, sourceTime: candidate.start };
  const payload = {
    intent: phaseTwoIntent.value,
    source_time: anchor.sourceTime,
    candidate_time: anchor.candidateTime,
    text: phaseTwoText.value.trim(),
    ready: true,
  };
  try {
    const url = editingNoteId
      ? `/api/projects/${encodeURIComponent(currentProject.id)}/editorial/notes/${encodeURIComponent(editingNoteId)}`
      : `/api/projects/${encodeURIComponent(currentProject.id)}/candidates/${encodeURIComponent(candidate.id)}/editorial/notes`;
    await requestJson(url, { method: editingNoteId ? "PATCH" : "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    resetFineTune();
    await loadCreativeContext();
    showStatus("Your precise change was saved locally. Nothing was sent to AI yet.", false);
  } catch (error) {
    showStatus(error.message || "Your change could not be saved.", true);
  }
}

function beginNoteEdit(note) {
  editingNoteId = note.id;
  phaseTwoIntent.value = note.intent;
  phaseTwoText.value = note.text || "";
  phaseTwoAnchorTime = { candidateTime: note.candidate_time, sourceTime: note.source_time };
  phaseTwoAnchor.textContent = `Editing the change marked at ${formatTimestamp(note.source_time)} in the original video.`;
  savePhaseTwoRequest.textContent = "Save updated change";
  phaseTwoText.focus();
}

async function deletePhaseTwoNote(noteId) {
  try {
    await requestJson(`/api/projects/${encodeURIComponent(currentProject.id)}/editorial/notes/${encodeURIComponent(noteId)}`, { method: "DELETE" });
    if (editingNoteId === noteId) resetFineTune();
    await loadCreativeContext();
    showStatus("The saved change was removed.", false);
  } catch (error) {
    showStatus(error.message || "The saved change could not be removed.", true);
  }
}

function markCandidateMoment() {
  const candidate = currentPhaseTwoCandidate();
  if (!candidate) return;
  const activeDraftVideo = activeView === "draft" ? narrationResult.querySelector("video") : null;
  const candidateTime = activeDraftVideo?.currentTime || phaseTwoPlayer.currentTime || 0;
  phaseTwoAnchorTime = { candidateTime, sourceTime: candidate.start + candidateTime };
  phaseTwoAnchor.textContent = `This change is marked at ${formatTimestamp(candidateTime)} in the draft (${formatTimestamp(phaseTwoAnchorTime.sourceTime)} in the original).`;
}

function markOriginalSourceMoment() {
  const sourceTime = originalPlayer.currentTime || 0;
  phaseTwoAnchorTime = { candidateTime: null, sourceTime };
  phaseTwoAnchor.textContent = `This change is marked at ${formatTimestamp(sourceTime)} in the original video.`;
}

function resetFineTune() {
  editingNoteId = null;
  phaseTwoAnchorTime = null;
  phaseTwoIntent.value = "clarify_hook";
  phaseTwoText.value = "";
  savePhaseTwoRequest.textContent = "Save this change";
  phaseTwoAnchor.textContent = "This change applies to the whole draft. Mark a moment only when timing matters.";
}

async function startNarrationRevision() {
  const candidate = currentPhaseTwoCandidate();
  const version = currentHistory?.versions?.at(-1);
  const draft = version?.narration_drafts?.find((item) => item.id === fineTuneDraftId);
  const readyNotes = (currentHistory?.notes || []).filter((note) => note.ready && note.version_id === version?.id);
  if (!candidate || !draft || !readyNotes.length) {
    showStatus("Open a narrated draft and save at least one precise change before rebuilding it.", true);
    return;
  }
  generateRevisedNarration.disabled = true;
  generateRevisedNarration.textContent = "Creating revised narration…";
  try {
    const project = await requestJson(
      `/api/projects/${encodeURIComponent(currentProject.id)}/candidates/${encodeURIComponent(candidate.id)}/editorial/narration`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(draft.request),
      },
    );
    displayProject(project, "Gemini is reviewing fresh bounded video evidence and your saved changes before creating a new narrated draft.");
  } catch (error) {
    showStatus(error.message || "The revised narrated draft could not be started.", true);
    generateRevisedNarration.textContent = "Create revised narrated draft";
    renderVisualDisclosure(currentHistory?.notes || []);
  }
}

async function resolveFailedDraft(candidateId, button) {
  if (!currentProject || currentProject.status === "rendering") return;
  button.disabled = true;
  button.textContent = "Resolving with Gemini…";
  try {
    const project = await requestJson(
      `/api/projects/${encodeURIComponent(currentProject.id)}/candidates/${encodeURIComponent(candidateId)}/editorial/narration/resolve-failure`,
      { method: "POST" },
    );
    displayProject(
      project,
      "Gemini is resolving the saved failure with the original brief, creative direction, rejected plan, exact issue, and fresh bounded video evidence.",
    );
  } catch (error) {
    showStatus(error.message || "The failed draft could not be sent back to Gemini for resolution.", true);
    renderProjectResults();
  }
}

async function startEditorialResolution() {
  const candidate = currentPhaseTwoCandidate();
  const readyNotes = (currentHistory?.notes || []).filter((note) => note.ready);
  if (!readyNotes.length) {
    showStatus("Save a precise change in Fine-tune before creating a visual-only draft.", true);
    return;
  }
  generateImprovedPreview.disabled = true;
  generateImprovedPreview.textContent = "Creating visual draft…";
  try {
    const project = await requestJson(`/api/projects/${encodeURIComponent(currentProject.id)}/candidates/${encodeURIComponent(candidate.id)}/editorial/resolve`, { method: "POST" });
    displayProject(project, "Gemini is reviewing only the disclosed source context. Your revised visual draft will appear here when local rendering finishes.");
  } catch (error) {
    showStatus(error.message || "The visual draft could not be started.", true);
    generateImprovedPreview.textContent = "Generate visual draft";
    renderVisualDisclosure(currentHistory?.notes || []);
  }
}

async function startFinalEditorialExport(candidateId, versionId) {
  try {
    const project = await requestJson(`/api/projects/${encodeURIComponent(currentProject.id)}/candidates/${encodeURIComponent(candidateId)}/editorial/versions/${encodeURIComponent(versionId)}/approve`, { method: "POST" });
    displayProject(project, "Creating your approved full-quality video locally.");
  } catch (error) {
    showStatus(error.message || "The full-quality video could not be started.", true);
  }
}

async function startNarrationQuality(candidateId, draftId) {
  try {
    const project = await requestJson(`/api/projects/${encodeURIComponent(currentProject.id)}/candidates/${encodeURIComponent(candidateId)}/editorial/narration/${encodeURIComponent(draftId)}/quality`, { method: "POST" });
    displayProject(project, "Gemini is reviewing screenshots from this draft once. It will not change the video.");
  } catch (error) {
    showStatus(error.message || "The visual quality check could not be started.", true);
  }
}

async function startNarrationExport(candidateId, draftId) {
  try {
    const project = await requestJson(`/api/projects/${encodeURIComponent(currentProject.id)}/candidates/${encodeURIComponent(candidateId)}/editorial/narration/${encodeURIComponent(draftId)}/approve`, { method: "POST" });
    displayProject(project, "Creating your approved full-quality video locally.");
  } catch (error) {
    showStatus(error.message || "The full-quality video could not be started.", true);
  }
}

async function loadInterview() {
  if (!currentProject) return;
  try {
    interviewDocument = await requestJson(`/api/projects/${encodeURIComponent(currentProject.id)}/interview`);
    renderInterview();
    renderAnalysis();
  } catch (error) {
    showStatus(error.message || "The saved project plan could not be loaded.", true);
  }
}

function renderInterview() {
  if (!interviewDocument) return;
  workspace.classList.toggle("assisted-mode", interviewDocument.mode !== "advanced");
  presentationMode.textContent = interviewDocument.mode === "advanced"
    ? "Hide advanced controls"
    : "Show advanced controls";
  interviewMessages.replaceChildren();
  for (const message of interviewDocument.messages) {
    const item = document.createElement("div");
    item.className = `interview-message ${message.role}`;
    item.textContent = message.text;
    interviewMessages.append(item);
  }
  interviewMessages.scrollTop = interviewMessages.scrollHeight;
  strategyBrief.replaceChildren();
  const brief = interviewDocument.brief || {};
  const primaryItems = [
    ["Outcome", brief.outcome_type?.replaceAll("_", " ")],
    ["Audience", brief.audience],
    ["Destinations", brief.destinations?.join(", ")],
    ["Viewer result", brief.viewer_outcome],
    ["Length", brief.duration_guidance],
  ].filter(([, value]) => value);
  const detailItems = [
    ["Industry", brief.industry],
    ["Key points", brief.key_points?.join("; ")],
    ["Structure", brief.recommended_structure?.join(" → ")],
    ["Tone", brief.tone],
    ["Call to action", brief.call_to_action],
    ["Constraints", brief.constraints?.join("; ")],
  ].filter(([, value]) => value);
  const items = [...primaryItems, ...detailItems];
  planStatus.textContent = interviewDocument.ready
    ? "Plan ready for analysis"
    : items.length
      ? "Planning in progress"
      : "Planning required";
  planStatus.className = `status-badge ${interviewDocument.ready ? "status-badge-success" : "status-badge-muted"}`;
  if (!items.length) {
    const empty = document.createElement("p");
    empty.className = "field-help";
    empty.textContent = "Gemini will build this as you talk. Analysis becomes available when the saved plan is ready.";
    strategyBrief.append(empty);
  } else {
    for (const item of primaryItems) strategyBrief.append(strategyItem(...item));
    if (detailItems.length) {
      const details = document.createElement("details");
      details.className = "plan-details";
      const summary = document.createElement("summary");
      summary.textContent = "More plan details";
      const body = document.createElement("div");
      body.className = "plan-details-body";
      for (const item of detailItems) body.append(strategyItem(...item));
      details.append(summary, body);
      strategyBrief.append(details);
    }
  }
  if (interviewDocument.plan_update_note) {
    const note = document.createElement("p");
    note.className = "plan-sync-note";
    note.textContent = interviewDocument.plan_update_note;
    strategyBrief.append(note);
  }
  planningSources.replaceChildren();
  const research = interviewDocument.research || [];
  const latestResearch = research.at(-1);
  if (latestResearch) {
    const label = document.createElement("strong");
    label.textContent = latestResearch.citations?.length
      ? "Sources used for the latest researched answer"
      : "Web research ran; Gemini returned no citable page";
    planningSources.append(label);
    for (const citation of latestResearch.citations || []) {
      const link = document.createElement("a");
      link.href = citation.url;
      link.target = "_blank";
      link.rel = "noreferrer";
      link.textContent = citation.title;
      planningSources.append(link);
    }
  }
  if (interviewDocument.suggest_advanced && interviewDocument.mode !== "advanced") {
    const suggestion = document.createElement("button");
    suggestion.type = "button";
    suggestion.className = "button-ghost button-small";
    suggestion.textContent = "Gemini suggests Advanced controls — enable them";
    suggestion.addEventListener("click", () => void togglePresentationMode("advanced"));
    strategyBrief.append(suggestion);
  }
  renderAnalysis();
}

function strategyItem(label, value) {
  const row = document.createElement("div");
  row.className = "strategy-item";
  const strong = document.createElement("strong");
  strong.textContent = label;
  const span = document.createElement("span");
  span.textContent = value;
  row.append(strong, span);
  return row;
}

async function sendInterviewTurn() {
  const message = interviewMessage.value.trim();
  if (!message) {
    showStatus("Write a message—or say “I don't know.”", true);
    return;
  }
  sendInterview.disabled = true;
  sendInterview.textContent = "Gemini is thinking…";
  try {
    const payload = { message };
    if (planningResearch.checked) payload.use_web_research = true;
    interviewDocument = await requestJson(`/api/projects/${encodeURIComponent(currentProject.id)}/interview`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    interviewMessage.value = "";
    planningResearch.checked = false;
    renderInterview();
    currentProject = await requestJson(`/api/projects/${encodeURIComponent(currentProject.id)}`);
    showStatus(interviewDocument.plan_update_note || "Your answer was saved locally.", false);
  } catch (error) {
    await loadInterview();
    showStatus(error.message || "Gemini could not continue the planning conversation.", true);
  } finally {
    sendInterview.disabled = false;
    sendInterview.textContent = "Send";
  }
}

async function togglePresentationMode(forcedMode = null) {
  if (!currentProject) return;
  if (!interviewDocument) await loadInterview();
  const mode = forcedMode || (interviewDocument?.mode === "advanced" ? "assisted" : "advanced");
  try {
    interviewDocument = await requestJson(`/api/projects/${encodeURIComponent(currentProject.id)}/interview/mode`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode }),
    });
    renderInterview();
    showStatus(mode === "advanced" ? "Advanced controls are visible for this project." : "The project is back to the simple assisted view.", false);
  } catch (error) {
    showStatus(error.message || "The control view could not be changed.", true);
  }
}

function renderProjectResults() {
  const ids = currentProject.editorial?.selected_candidate_ids || [];
  const queuedByCandidate = new Map(
    (currentProject.draft_queue?.items || []).map((item) => [item.candidate_id, item]),
  );
  projectResults.replaceChildren();
  for (const id of ids) {
    const candidate = currentProject.candidates.find((item) => item.id === id);
    const history = historyByCandidate.get(id);
    const version = history?.versions?.at(-1);
    const drafts = version?.narration_drafts || [];
    const draft = drafts.at(-1);
    const queued = queuedByCandidate.get(id);
    let label = "Not created";
    if (draft?.artifacts?.output_path || version?.artifacts?.output_path) label = "Final video ready";
    else if (
      currentProject.status === "rendering"
      && currentProject.active_stage === "export"
      && currentProject.active_candidate_id === id
    ) label = "Approved";
    else if (draft) label = "Draft ready to review";
    else if (queued?.status === "failed") label = "Draft failed";
    else if (currentProject.last_error_candidate_id === id && currentProject.error) label = "Draft failed";
    else if (queued?.status === "creating") label = "Creating draft";
    else if (queued?.status === "waiting") label = "Waiting to create";
    const card = document.createElement("article");
    card.className = "result-card";
    const title = document.createElement("h4");
    title.textContent = candidate?.title || id;
    const state = document.createElement("span");
    state.className = `status-badge ${label.toLowerCase().includes("ready") || label === "Approved" ? "status-badge-success" : label.includes("Creating") ? "status-badge-info" : label.includes("failed") ? "status-badge-warning" : "status-badge-muted"}`;
    state.textContent = label;
    const copy = document.createElement("p");
    copy.className = "field-help";
    copy.textContent = label === "Draft failed"
      ? queued?.error || currentProject.error || "This source moment failed before a video draft was created."
      : draft
        ? "Open the generated video to review it before approval."
        : "This selected source moment has not produced a video draft yet.";
    card.append(title, state, copy);
    if (draft) {
      const open = document.createElement("button");
      open.type = "button";
      open.className = "button-secondary button-small";
      open.textContent = "Open generated draft";
      open.addEventListener("click", () => {
        phaseTwoCandidateId = id;
        fineTuneCandidateId = null;
        goToView("draft");
      });
      card.append(open);
    } else if (label === "Draft failed") {
      const resolve = document.createElement("button");
      resolve.type = "button";
      resolve.className = "button-primary button-large resolve-failure-action";
      resolve.disabled = currentProject.status === "rendering";
      resolve.textContent = currentProject.status === "rendering" ? "Resolving with Gemini…" : "Resolve with Gemini";
      resolve.addEventListener("click", () => void resolveFailedDraft(id, resolve));
      card.append(resolve);
    } else if (label === "Not created") {
      const setup = document.createElement("button");
      setup.type = "button";
      setup.className = "button-ghost button-small";
      setup.textContent = "Return to draft setup";
      setup.addEventListener("click", () => goToView("create"));
      card.append(setup);
    }
    projectResults.append(card);
  }
  renderDirectionControls();
  renderWorkflowSteps({
    previewReady: currentProject.completed_stages.includes("preview"),
    hasSelections: Boolean(ids.length),
    resultsAvailable: projectHasDraftState(currentProject) || historyHasDrafts(),
  });
}

function startPolling() {
  if (pollingTimer || pollingInFlight || !currentProject) return;
  pollingFailures = 0;
  schedulePoll(2000);
}

function schedulePoll(delay) {
  if (pollingTimer || !currentProject) return;
  pollingTimer = window.setTimeout(() => {
    pollingTimer = null;
    void pollProject();
  }, delay);
}

async function pollProject() {
  if (!currentProject || pollingInFlight) return;
  pollingInFlight = true;
  const projectId = currentProject.id;
  const priorOperation = currentProject.active_operation?.kind;
  const wasAnalysis = priorOperation === "analysis";
  const wasDraftBatch = priorOperation === "drafts";
  try {
    const project = await requestJson(`/api/projects/${encodeURIComponent(projectId)}`);
    pollingFailures = 0;
    if (isWorking(project)) {
      currentProject = project;
      renderOperationState(project);
      renderAnalysis();
      showStatus(operationDisplay(project).label, false);
      return;
    }
    stopPolling();
    if (wasAnalysis && project.completed_stages.includes("preview") && !project.error) {
      activeView = "review";
    } else if (wasDraftBatch) activeView = "results";
    const failedDrafts = (project.draft_queue?.items || []).filter((item) => item.status === "failed").length;
    const completionMessage = wasAnalysis
      ? "Your source selections are ready to review."
      : priorOperation === "drafts"
        ? failedDrafts
          ? `${failedDrafts} draft${failedDrafts === 1 ? "" : "s"} need attention. The other completed drafts were preserved.`
          : "Your drafts are ready to review."
        : "Your video task is ready to review.";
    displayProject(project, project.error || completionMessage);
  } catch {
    pollingFailures += 1;
    const delay = Math.min(10000, 2000 * (2 ** Math.min(pollingFailures, 3)));
    showStatus(`The local connection was interrupted. Retrying in ${Math.round(delay / 1000)} seconds; your work is still running.`, true);
    schedulePoll(delay);
  } finally {
    pollingInFlight = false;
    if (currentProject?.id === projectId && isWorking(currentProject) && !pollingTimer) schedulePoll(2000);
  }
}

function stopPolling() {
  if (pollingTimer) window.clearTimeout(pollingTimer);
  pollingTimer = null;
  pollingFailures = 0;
}

function showStatus(message, isError) {
  if (workspace.classList.contains("hidden")) {
    showHomeStatus(message, isError);
    return;
  }
  statusPanel.classList.remove("hidden");
  statusPanel.classList.toggle("error", isError);
  statusMessage.textContent = message;
}

function showHomeStatus(message, isError) {
  homeStatusPanel.classList.remove("hidden");
  homeStatusPanel.classList.toggle("error", isError);
  homeStatusMessage.textContent = message;
}

function finishedVideoFolderButton() {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "button-primary button-large final-output-action";
  button.textContent = "Open finished video folder";
  button.addEventListener("click", async () => {
    button.disabled = true;
    button.textContent = "Opening folder…";
    try {
      await requestJson(
        `/api/projects/${encodeURIComponent(currentProject.id)}/outputs/open-folder`,
        { method: "POST" },
      );
      showStatus("The finished video folder was opened on this computer.", false);
    } catch (error) {
      showStatus(error.message || "The finished video folder could not be opened.", true);
    } finally {
      button.disabled = false;
      button.textContent = "Open finished video folder";
    }
  });
  return button;
}

function hideHomeStatus() { homeStatusPanel.classList.add("hidden"); }
function mediaUrl(path) { return `/media/${encodeURIComponent(currentProject.id)}/${path}`; }
function labeledControl(labelText, control) { const label = document.createElement("label"); label.className = "field"; const text = document.createElement("span"); text.textContent = labelText; label.append(text, control); return label; }
function isWorking(project) {
  return ["analyzing", "rendering"].includes(project?.status)
    || Boolean(project?.active_operation && !project.active_operation.retryable);
}
function operationDisplay(project) {
  const operation = project.active_operation;
  if (project.status === "failed") return { label: operation?.milestone || "Needs attention", className: "state-attention" };
  if (operation && isWorking(project)) {
    const progress = operation.total_units > 1 ? ` · ${operation.completed_units}/${operation.total_units}` : "";
    return { label: `${operation.milestone}${progress}`, className: "state-working" };
  }
  if (project.status === "analyzing") return { label: "Analyzing the source", className: "state-working" };
  if (project.status === "rendering") return { label: "Rendering locally", className: "state-working" };
  if (projectHasDraftState(project)) return { label: "Video drafts ready to review", className: "state-draft-ready" };
  if (project.editorial?.selected_candidate_ids?.length) return { label: "Ready to create video drafts", className: "state-ready" };
  if (project.completed_stages?.includes("preview")) return { label: "Source moments ready to select", className: "state-ready" };
  return { label: "Ready to plan", className: "state-ready" };
}
function projectStatusLabel(status) { return ({ ready: "Ready", analyzing: "Working", review: "Ready to review", rendering: "Rendering", complete: "Finished", failed: "Needs attention" })[status] || "Saved"; }
function projectStatusBadge(status) { return ({ ready: "status-badge-muted", analyzing: "status-badge-info", review: "status-badge-success", rendering: "status-badge-info", complete: "status-badge-success", failed: "status-badge-warning" })[status] || "status-badge-muted"; }
function projectSummary(project) { const parts = []; if (project.candidate_count) parts.push(`${project.candidate_count} source moment${project.candidate_count === 1 ? "" : "s"}`); if (project.editorial_candidate_count) parts.push(`${project.editorial_candidate_count} selected`); return parts.length ? parts.join(" · ") : "Video is ready to analyze"; }
function intentLabel(intent) { return ({ clarify_hook: "Make the opening stronger", caption_or_overlay: "Add or improve on-screen text", audio_cleanup: "Clean up existing sound", start_earlier: "Start earlier", start_later: "Start later", end_earlier: "End earlier", end_later: "End later", remove_second_half: "Remove the second half", other: "Something else" })[intent] || "Saved change"; }
function voiceLabel(value) { return ({ Kore: "Clear and confident voice", Aoede: "Warm and conversational voice", Charon: "Energetic and direct voice" })[value] || "AI voice"; }
function formatTimestamp(value) { const seconds = Math.max(0, Number(value) || 0); const minutes = Math.floor(seconds / 60); return `${String(minutes).padStart(2, "0")}:${(seconds - minutes * 60).toFixed(2).padStart(5, "0")}`; }
function formatDuration(value) { const seconds = Math.round(Math.max(0, Number(value) || 0)); return seconds >= 60 ? `${Math.floor(seconds / 60)}m ${seconds % 60}s` : `${seconds}s`; }
function formatSeconds(value) { return `${Math.max(0, Number(value) || 0).toFixed(1)} seconds`; }
function formatBytes(value) { return value < 1024 * 1024 ? `${Math.ceil(value / 1024)} KB` : `${(value / (1024 * 1024)).toFixed(1)} MB`; }
function formatDate(value) { const date = new Date(value); return Number.isNaN(date.getTime()) ? "recently" : date.toLocaleString([], { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" }); }

void loadProjectFromUrl();
