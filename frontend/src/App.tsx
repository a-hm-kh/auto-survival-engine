import { useEffect, useState } from "react";
import {
  Activity, AlertCircle, ArrowDownRight, ArrowUpRight, Bell, BookOpen,
  CalendarDays, CheckCircle2, ChevronDown, CircleHelp, Clock3, Command,
  Compass, Film, Gauge, LayoutDashboard, Lightbulb, ListVideo, Menu,
  MoreHorizontal, Pause, Play, Plus, Radio, Search, Settings2, ShieldCheck,
  Sparkles, Target, TrendingUp, UploadCloud, Users, Video, WandSparkles,
  Youtube, Zap
} from "lucide-react";

type NavItem = { label: string; icon: typeof LayoutDashboard; group: string };
const navItems: NavItem[] = [
  { label: "Overview", icon: LayoutDashboard, group: "WORKSPACE" },
  { label: "Content Production", icon: WandSparkles, group: "WORKSPACE" },
  { label: "Content Calendar", icon: CalendarDays, group: "WORKSPACE" },
  { label: "Niche Intelligence", icon: Target, group: "INTELLIGENCE" },
  { label: "Competitor Research", icon: Compass, group: "INTELLIGENCE" },
  { label: "Analytics & Learning", icon: TrendingUp, group: "INTELLIGENCE" },
  { label: "Publishing Queue", icon: UploadCloud, group: "CHANNEL" },
  { label: "Media Library", icon: Film, group: "CHANNEL" },
  { label: "Automation", icon: Zap, group: "SYSTEM" },
  { label: "Settings", icon: Settings2, group: "SYSTEM" },
];

const metrics = [
  { label: "Total views", value: "—", change: "Connect channel", icon: Activity, tone: "violet" },
  { label: "Subscribers", value: "—", change: "Connect channel", icon: Users, tone: "blue" },
  { label: "Watch time", value: "—", change: "Connect channel", icon: Clock3, tone: "orange" },
  { label: "Videos published", value: "0", change: "No uploads yet", icon: Video, tone: "green" },
];

const chartValues = [22, 29, 25, 37, 32, 44, 40, 51, 47, 58, 53, 66, 61, 73, 68, 82, 75, 89, 84, 96, 90, 100, 94, 108];
const tasks = [
  { title: "Connect your YouTube channel", detail: "Authorize read and publishing access", state: "ACTION REQUIRED", icon: Youtube, color: "red" },
  { title: "Run niche discovery", detail: "Compare global English-language content opportunities", state: "NEXT STEP", icon: Target, color: "violet" },
  { title: "Review and approve a niche", detail: "Validate demand, competition and production feasibility", state: "AFTER RESEARCH", icon: Sparkles, color: "orange" },
];
const jobs = [
  { name: "Local API", detail: "Backend service", status: "Not connected", dot: "muted" },
  { name: "Production pipeline", detail: "No active jobs", status: "Idle", dot: "green" },
  { name: "YouTube connection", detail: "Channel authorization", status: "Disconnected", dot: "muted" },
];


type StudioProject = { id: string; title: string; format: string; status: string };
type StudioDay = { day_number: number; title: string; narration: string; visual_prompts: string[]; status: string };
type ScenePlan = { day_number: number; title: string; scene_count: number; estimated_duration_seconds: number; scenes: Array<{ scene_id: string; scene_number: number; shot_type: string; narration_segment: string; visual_prompt: string; duration_seconds: number; sound_cue: string; transition: string; asset_status: string; image_file?: string }> };
type RenderedVideo = { day_number: number; video_file: string; subtitle_file: string; duration_seconds: number; resolution: string };
type EditorialScript = { title: string; narration: string; word_count: number; estimated_duration_seconds: number; visual_beats: string[] };
type Bible = { setting: string; protagonist: string; survival_rules: string; tone_and_style: string; continuity_notes: string };
const emptyBible: Bible = { setting: "", protagonist: "", survival_rules: "", tone_and_style: "", continuity_notes: "" };

function ContentStudio({ apiConnected, workerReady, voiceoverReady, soundEffectsReady, imageGenerationReady, videoReady, editorialReady, videoAssemblyReady, onNotice }: {
  apiConnected: boolean; workerReady: boolean; voiceoverReady: boolean; soundEffectsReady: boolean; imageGenerationReady: boolean; videoReady: boolean; editorialReady: boolean; videoAssemblyReady: boolean; onNotice: (message: string) => void;
}) {
  const [projects, setProjects] = useState<StudioProject[]>([]);
  const [projectId, setProjectId] = useState("");
  const [title, setTitle] = useState("New Content Project");
  const [bible, setBible] = useState<Bible>(emptyBible);
  const [days, setDays] = useState<StudioDay[]>([]);
  const [batch, setBatch] = useState(1);
  const [useLearningBrief, setUseLearningBrief] = useState(false);
  const [busy, setBusy] = useState(false);
  const [activeJobId, setActiveJobId] = useState("");
  const [jobState, setJobState] = useState<{ status: string; progress: number; error_message: string | null } | null>(null);
  const [refreshToken, setRefreshToken] = useState(0);
  const [voiceGain, setVoiceGain] = useState(1.0);
  const [effectsGain, setEffectsGain] = useState(0.18);
  const [scenePlans, setScenePlans] = useState<ScenePlan[]>([]);
  const [renderedVideos, setRenderedVideos] = useState<RenderedVideo[]>([]);
  const [shortScript, setShortScript] = useState<EditorialScript | null>(null);
  const [longScript, setLongScript] = useState<EditorialScript | null>(null);
  const [shortVoiceUrl, setShortVoiceUrl] = useState("");
  const [longVoiceUrl, setLongVoiceUrl] = useState("");
  const [shortVideoUrl, setShortVideoUrl] = useState("");
  const [longVideoUrl, setLongVideoUrl] = useState("");
  const [allDaysApproved, setAllDaysApproved] = useState(false);
  const [pilotNiche, setPilotNiche] = useState("");
  const [pilotAngle, setPilotAngle] = useState("");
  const [pilotAudience, setPilotAudience] = useState("Global English-speaking beginners");
  const [pilotFormat, setPilotFormat] = useState<"short" | "long">("short");
  const [pilotSources, setPilotSources] = useState("[]");
  const [pilotDraft, setPilotDraft] = useState<{title:string;narration:string;word_count:number;visual_beats:string[];status:string;warnings:string[]} | null>(null);
  const [pilotProduction, setPilotProduction] = useState<{
    status: string;
    video_file: string;
    video_available: boolean;
    voiceover_available: boolean;
    scene_count: number;
    warnings: string[];
    sound_design?: { mode: string; scene_profiles: string[]; scene_count: number; limitations: string };
    visual_direction?: {
      style_bible: string;
      limitations: string;
      scenes: { scene_index: number; scene_type: string; shot_framing: string; visual_focus: string; composition: string; camera_movement: string; description: string }[];
    };
    render?: {
      scene_timing?: { scene_index: number; duration_seconds: number; caption: string; camera_motion: string }[];
      timing_method?: string;
      technical_check?: { verified: boolean; video_codec: string; audio_codec: string; width: number; height: number; duration_seconds: number; has_audio: boolean; has_video: boolean };
    };
  } | null>(null);

  const loadProjects = async () => {
    const response = await fetch("http://127.0.0.1:8765/api/projects");
    if (!response.ok) throw new Error("Could not load projects");
    const data = await response.json() as { items: StudioProject[] };
    setProjects(data.items);
    if (!projectId && data.items.length) setProjectId(data.items[0].id);
  };

  useEffect(() => {
    if (!apiConnected) return;
    void loadProjects().catch(() => onNotice("Could not load projects from the local API."));
  }, [apiConnected]);

  useEffect(() => {
    if (!apiConnected || !projectId) { setPilotDraft(null); setPilotProduction(null); return; }
    let active = true;
    const loadPilot = async () => {
      const [scriptResponse, productionResponse] = await Promise.all([
        fetch("http://127.0.0.1:8765/api/projects/" + projectId + "/pilot-script"),
        fetch("http://127.0.0.1:8765/api/projects/" + projectId + "/pilot-production")
      ]);
      if (scriptResponse.ok) {
        const data = await scriptResponse.json() as {script: typeof pilotDraft};
        if (active) setPilotDraft(data.script);
      }
      if (productionResponse.ok) {
        const data = await productionResponse.json() as {production: typeof pilotProduction};
        if (active) setPilotProduction(data.production);
      }
    };
    void loadPilot().catch(() => onNotice("Could not load pilot production status."));
    return () => { active = false; };
  }, [apiConnected, projectId, refreshToken]);

  useEffect(() => {
    if (!apiConnected || !projectId) {
      setBible(emptyBible); setDays([]); setScenePlans([]); setShortScript(null); setLongScript(null); setShortVoiceUrl(""); setLongVoiceUrl(""); setShortVideoUrl(""); setLongVideoUrl(""); setAllDaysApproved(false); return;
    }
    let active = true;
    const load = async () => {
      const base = "http://127.0.0.1:8765/api/projects/" + projectId;
      const [bibleResponse, daysResponse, plansResponse, allDaysResponse, shortScriptResponse, longScriptResponse] = await Promise.all([
        fetch(base + "/story-bible"),
        fetch(base + "/story-days?batch=" + batch),
        fetch(base + "/scene-plans?batch=" + batch),
        fetch(base + "/story-days"),
        fetch(base + "/editorial/short-script?batch=" + batch),
        fetch(base + "/editorial/long-script"),
      ]);
      if (bibleResponse.ok) {
        const data = await bibleResponse.json() as Bible;
        if (active) setBible(data);
      } else if (bibleResponse.status === 404 && active) setBible(emptyBible);
      if (daysResponse.ok) {
        const data = await daysResponse.json() as { items: StudioDay[] };
        if (active) setDays(data.items);
      }
      if (plansResponse.ok) {
        const data = await plansResponse.json() as { items: ScenePlan[] };
        if (active) setScenePlans(data.items);
      }
      if (allDaysResponse.ok) {
        const data = await allDaysResponse.json() as { items: StudioDay[] };
        if (active) setAllDaysApproved(data.items.length === 100 && data.items.every((day) => day.status === "approved"));
      }
      if (shortScriptResponse.ok) {
        const data = await shortScriptResponse.json() as { script: EditorialScript | null };
        if (active) setShortScript(data.script);
      }
      if (longScriptResponse.ok) {
        const data = await longScriptResponse.json() as { script: EditorialScript | null };
        if (active) setLongScript(data.script);
      }
      const [shortVoiceResponse, longVoiceResponse] = await Promise.all([
        fetch(base + "/editorial/short-voiceover?batch=" + batch),
        fetch(base + "/editorial/long-voiceover"),
      ]);
      if (shortVoiceResponse.ok) {
        const data = await shortVoiceResponse.json() as { audio_url: string | null };
        if (active) setShortVoiceUrl(data.audio_url ? "http://127.0.0.1:8765" + data.audio_url : "");
      }
      if (longVoiceResponse.ok) {
        const data = await longVoiceResponse.json() as { audio_url: string | null };
        if (active) setLongVoiceUrl(data.audio_url ? "http://127.0.0.1:8765" + data.audio_url : "");
      }
      const [shortVideoResponse, longVideoResponse] = await Promise.all([
        fetch(base + "/editorial/short-video?batch=" + batch),
        fetch(base + "/editorial/long-video"),
      ]);
      if (shortVideoResponse.ok) {
        const data = await shortVideoResponse.json() as { video_url: string | null };
        if (active) setShortVideoUrl(data.video_url ? "http://127.0.0.1:8765" + data.video_url : "");
      }
      if (longVideoResponse.ok) {
        const data = await longVideoResponse.json() as { video_url: string | null };
        if (active) setLongVideoUrl(data.video_url ? "http://127.0.0.1:8765" + data.video_url : "");
      }
      const videosResponse = await fetch(base + "/videos?batch=" + batch);
      if (videosResponse.ok) {
        const data = await videosResponse.json() as { items: RenderedVideo[] };
        if (active) setRenderedVideos(data.items);
      }
    };
    void load().catch(() => onNotice("Could not load this project's story data."));
    return () => { active = false; };
  }, [apiConnected, projectId, batch, refreshToken]);

  useEffect(() => {
    if (!apiConnected || !activeJobId || (jobState && ["completed", "failed", "cancelled"].includes(jobState.status))) return;
    let active = true;
    const poll = async () => {
      try {
        const response = await fetch("http://127.0.0.1:8765/api/jobs?limit=100");
        if (!response.ok) return;
        const data = await response.json() as { items: Array<{ id: string; status: string; progress: number; error_message: string | null }> };
        const current = data.items.find((item) => item.id === activeJobId);
        if (active && current) {
          setJobState(current);
          if (current.status === "completed") setRefreshToken((value) => value + 1);
        }
      } catch { /* Keep the last known job state while the local API reconnects. */ }
    };
    void poll();
    const timer = window.setInterval(() => { void poll(); }, 2500);
    return () => { active = false; window.clearInterval(timer); };
  }, [apiConnected, activeJobId, jobState?.status]);

  const createProject = async () => {
    if (!title.trim()) return;
    setBusy(true);
    try {
      const response = await fetch("http://127.0.0.1:8765/api/projects", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title, format: "series" }),
      });
      if (!response.ok) throw new Error("Project creation failed");
      const project = await response.json() as StudioProject;
      await fetch("http://127.0.0.1:8765/api/projects/" + project.id + "/story-bible", {
        method: "PUT", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(emptyBible),
      });
      setProjects((current) => [project, ...current]);
      setProjectId(project.id); setBatch(1);
      onNotice("Project created. Fill in its Story Bible before generating a batch.");
    } catch { onNotice("Could not create the project. Check that the local API is running."); }
    finally { setBusy(false); }
  };

  const saveBible = async () => {
    if (!projectId) return;
    setBusy(true);
    try {
      const response = await fetch("http://127.0.0.1:8765/api/projects/" + projectId + "/story-bible", {
        method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(bible),
      });
      if (!response.ok) throw new Error("Save failed");
      onNotice("Story Bible saved locally.");
    } catch { onNotice("Could not save the Story Bible."); }
    finally { setBusy(false); }
  };


  const setDayStatus = async (day: StudioDay, status: string) => {
    if (!projectId) return;
    setBusy(true);
    try {
      const response = await fetch("http://127.0.0.1:8765/api/projects/" + projectId + "/story-days/" + day.day_number, {
        method: "PUT", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: day.title, narration: day.narration, visual_prompts: day.visual_prompts, status }),
      });
      if (!response.ok) throw new Error("Could not update review status");
      setDays((current) => current.map((item) => item.day_number === day.day_number ? { ...item, status } : item));
    } catch { onNotice("Could not update Day " + day.day_number + "."); }
    finally { setBusy(false); }
  };

  const generateVoiceover = async () => {
    if (!projectId) return;
    setBusy(true);
    try {
      const response = await fetch("http://127.0.0.1:8765/api/projects/" + projectId + "/voiceover?batch=" + batch, { method: "POST" });
      const data = await response.json() as { detail?: string; job?: { id: string; status: string; progress: number; error_message: string | null } };
      if (!response.ok) throw new Error(data.detail || "Could not queue voiceover");
      if (data.job) {
        setActiveJobId(data.job.id);
        setJobState({ status: data.job.status, progress: data.job.progress, error_message: data.job.error_message });
      }
      onNotice("Voiceover queued. Ten separate MP3 files will be saved locally.");
    } catch (error) { onNotice(error instanceof Error ? error.message : "Could not queue voiceover."); }
    finally { setBusy(false); }
  };

  const generateSoundEffects = async () => {
    if (!projectId) return;
    setBusy(true);
    try {
      const response = await fetch("http://127.0.0.1:8765/api/projects/" + projectId + "/sound-effects?batch=" + batch, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ voice_gain: voiceGain, effects_gain: effectsGain }) });
      const data = await response.json() as { detail?: string; job?: { id: string; status: string; progress: number; error_message: string | null } };
      if (!response.ok) throw new Error(data.detail || "Could not queue sound design");
      if (data.job) {
        setActiveJobId(data.job.id);
        setJobState({ status: data.job.status, progress: data.job.progress, error_message: data.job.error_message });
      }
      onNotice("Sound design queued with your selected layer levels. Effects are automatically ducked under speech.");
    } catch (error) { onNotice(error instanceof Error ? error.message : "Could not queue sound effects."); }
    finally { setBusy(false); }
  };


  const buildShotLists = async () => {
    if (!projectId) return;
    setBusy(true);
    try {
      const response = await fetch("http://127.0.0.1:8765/api/projects/" + projectId + "/scene-plans?batch=" + batch, { method: "POST" });
      const data = await response.json() as { detail?: string; days_planned?: number; scene_count?: number; estimated_duration_seconds?: number; plans?: ScenePlan[] };
      if (!response.ok) throw new Error(data.detail || "Could not build shot lists");
      setScenePlans(data.plans || []);
      onNotice("Shot lists saved: " + data.days_planned + " days, " + data.scene_count + " scenes. Visual assets are still pending.");
    } catch (error) { onNotice(error instanceof Error ? error.message : "Could not build shot lists."); }
    finally { setBusy(false); }
  };


  const generateImages = async () => {
    if (!projectId) return;
    setBusy(true);
    try {
      const response = await fetch("http://127.0.0.1:8765/api/projects/" + projectId + "/images?batch=" + batch, { method: "POST" });
      const data = await response.json() as { detail?: string; scene_count?: number; job?: { id: string; status: string; progress: number; error_message: string | null } };
      if (!response.ok) throw new Error(data.detail || "Could not queue image generation");
      if (data.job) {
        setActiveJobId(data.job.id);
        setJobState({ status: data.job.status, progress: data.job.progress, error_message: data.job.error_message });
      }
      onNotice("Image generation queued for " + data.scene_count + " scenes. Files are saved locally as they finish.");
    } catch (error) { onNotice(error instanceof Error ? error.message : "Could not queue image generation."); }
    finally { setBusy(false); }
  };

  const renderVideos = async () => {
    if (!projectId) return;
    setBusy(true);
    try {
      const response = await fetch("http://127.0.0.1:8765/api/projects/" + projectId + "/render-video?batch=" + batch, { method: "POST" });
      const data = await response.json() as { detail?: string; job?: { id: string; status: string; progress: number; error_message: string | null } };
      if (!response.ok) throw new Error(data.detail || "Could not queue video rendering");
      if (data.job) {
        setActiveJobId(data.job.id);
        setJobState({ status: data.job.status, progress: data.job.progress, error_message: data.job.error_message });
      }
      onNotice("Video rendering queued: ten separate vertical daily clips. This is not yet the combined batch Short.");
    } catch (error) { onNotice(error instanceof Error ? error.message : "Could not queue video rendering."); }
    finally { setBusy(false); }
  };

  const queueEditorial = async (kind: "short-script" | "long-script") => {
    if (!projectId) return;
    setBusy(true);
    try {
      const url = "http://127.0.0.1:8765/api/projects/" + projectId + "/editorial/" + kind +
        (kind === "short-script" ? "?batch=" + batch : "");
      const response = await fetch(url, { method: "POST" });
      const data = await response.json() as { detail?: string; job?: { id: string; status: string; progress: number; error_message: string | null } };
      if (!response.ok) throw new Error(data.detail || "Could not queue editorial writing");
      if (data.job) {
        setActiveJobId(data.job.id);
        setJobState({ status: data.job.status, progress: data.job.progress, error_message: data.job.error_message });
      }
      onNotice(kind === "short-script"
        ? "Short recap writing queued for batch " + batch + "."
        : "Full 100-day film script writing queued.");
    } catch (error) { onNotice(error instanceof Error ? error.message : "Could not queue editorial writing."); }
    finally { setBusy(false); }
  };

  const queueEditorialVoiceover = async (kind: "short" | "long") => {
    if (!projectId) return;
    setBusy(true);
    try {
      const url = "http://127.0.0.1:8765/api/projects/" + projectId + "/editorial/" +
        (kind === "short" ? "short-voiceover?batch=" + batch : "long-voiceover");
      const response = await fetch(url, { method: "POST" });
      const data = await response.json() as { detail?: string; job?: { id: string; status: string; progress: number; error_message: string | null } };
      if (!response.ok) throw new Error(data.detail || "Could not queue editorial voiceover");
      if (data.job) {
        setActiveJobId(data.job.id);
        setJobState({ status: data.job.status, progress: data.job.progress, error_message: data.job.error_message });
      }
      onNotice(kind === "short" ? "Batch Short voiceover queued." : "Long-form film voiceover queued.");
    } catch (error) { onNotice(error instanceof Error ? error.message : "Could not queue editorial voiceover."); }
    finally { setBusy(false); }
  };

  const queueEditorialVideo = async (kind: "short" | "long") => {
    if (!projectId) return;
    setBusy(true);
    try {
      const url = "http://127.0.0.1:8765/api/projects/" + projectId + "/editorial/" +
        (kind === "short" ? "short-video?batch=" + batch : "long-video");
      const response = await fetch(url, { method: "POST" });
      const data = await response.json() as { detail?: string; job?: { id: string; status: string; progress: number; error_message: string | null } };
      if (!response.ok) throw new Error(data.detail || "Could not queue final video assembly");
      if (data.job) {
        setActiveJobId(data.job.id);
        setJobState({ status: data.job.status, progress: data.job.progress, error_message: data.job.error_message });
      }
      onNotice(kind === "short"
        ? "Final batch Short assembly queued. It uses the editorial voiceover and one representative image from each day."
        : "Full-film assembly queued. It uses the long narration and a chronological image from each of the 100 days.");
    } catch (error) { onNotice(error instanceof Error ? error.message : "Could not queue final video assembly."); }
    finally { setBusy(false); }
  };

  const approvePilotScript = async () => {
    if (!projectId) return;
    setBusy(true);
    try {
      const response = await fetch("http://127.0.0.1:8765/api/projects/" + projectId + "/pilot-script/approve", { method: "POST" });
      const data = await response.json() as { detail?: string; script?: typeof pilotDraft };
      if (!response.ok || !data.script) throw new Error(data.detail || "Could not approve script");
      setPilotDraft(data.script);
      onNotice("Script approved for production. You can now render the pilot.");
    } catch (error) { onNotice(error instanceof Error ? error.message : "Could not approve pilot script."); }
    finally { setBusy(false); }
  };

  const queuePilotProduction = async () => {
    if (!projectId) return;
    setBusy(true);
    try {
      const response = await fetch("http://127.0.0.1:8765/api/editorial/pilot-production", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ project_id: projectId })
      });
      const data = await response.json() as { detail?: string; job?: {id:string;status:string;progress:number;error_message:string|null} };
      if (!response.ok) throw new Error(data.detail || "Could not queue pilot production");
      if (data.job) { setActiveJobId(data.job.id); setJobState({status:data.job.status,progress:data.job.progress,error_message:data.job.error_message}); }
      onNotice("Pilot production queued: scene images, narration, ducked soundscape and video render.");
    } catch (error) { onNotice(error instanceof Error ? error.message : "Could not queue pilot production."); }
    finally { setBusy(false); }
  };

  const queuePilotScript = async () => {
    if (!projectId) return;
    setBusy(true);
    try {
      const response = await fetch("http://127.0.0.1:8765/api/editorial/pilot-script", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ project_id: projectId, niche: pilotNiche, angle: pilotAngle,
          audience: pilotAudience, content_format: pilotFormat, sources: JSON.parse(pilotSources), evidence: {} })
      });
      const data = await response.json() as { detail?: string; job?: {id:string;status:string;progress:number;error_message:string|null} };
      if (!response.ok) throw new Error(data.detail || "Could not queue pilot script");
      if (data.job) { setActiveJobId(data.job.id); setJobState({status:data.job.status,progress:data.job.progress,error_message:data.job.error_message}); }
      onNotice("Niche pilot script queued. It will be saved as a draft and still requires human review.");
    } catch (error) { onNotice(error instanceof Error ? error.message : "Could not queue pilot script. Check source JSON."); }
    finally { setBusy(false); }
  };

  const generateBatch = async () => {
    if (!projectId) return;
    setBusy(true);
    try {
      const response = await fetch("http://127.0.0.1:8765/api/projects/" + projectId + "/generate-batch?batch=" + batch + "&use_learning_brief=" + String(useLearningBrief), { method: "POST" });
      const data = await response.json() as { detail?: string; job?: { id: string; status: string; progress: number; error_message: string | null } };
      if (!response.ok) throw new Error(data.detail || "Could not queue generation");
      if (data.job) {
        setActiveJobId(data.job.id);
        setJobState({ status: data.job.status, progress: data.job.progress, error_message: data.job.error_message });
      }
      onNotice("Batch " + batch + " queued. The worker will save each generated day as a review draft.");
    } catch (error) {
      onNotice(error instanceof Error ? error.message : "Could not queue story generation.");
    } finally { setBusy(false); }
  };

  return <section className="studio-page">
    <div className="studio-heading"><div><div className="eyebrow"><span className="eyebrow-line" /> NICHE-LED CONTENT WORKSPACE</div><h1>Content Production<span className="accent">.</span></h1><p>Turn validated niche ideas into reviewed scripts and rendered pilot videos.</p></div>
      <div className="studio-status"><span>{workerReady ? "AI story generator ready" : "Story AI not configured"}</span><span>{imageGenerationReady ? "Image provider ready" : "Image provider not configured"}</span></div>
    </div>
    {!imageGenerationReady && <div className="studio-provider-note">To enable real image creation, add ASE_IMAGE_MODEL and ASE_IMAGE_API_KEY to your private AutoSurvivalEngine .env file, then restart the app. Hosted image generation may incur charges.</div>}
    <div className="studio-layout">
      <aside className="studio-panel">
        <h2>Projects</h2>
        <div className="studio-create"><input value={title} onChange={(event) => setTitle(event.target.value)} placeholder="New project name" /><button disabled={!apiConnected || busy} onClick={() => void createProject()}>Create</button></div>
        <div className="studio-project-list">
          {projects.map((project) => <button key={project.id} className={project.id === projectId ? "studio-project selected" : "studio-project"} onClick={() => setProjectId(project.id)}><strong>{project.title}</strong><span>100-day series · {project.status}</span></button>)}
          {!projects.length && <p className="studio-muted">No story projects yet.</p>}
        </div>
      </aside>
      <div className="studio-main">
        {!projectId ? <div className="studio-panel studio-empty"><BookOpen size={24} /><strong>Create your first story project</strong><span>It will appear here once saved.</span></div> : <>
          <section className="studio-panel">
            <div className="studio-panel-heading"><div><h2>Niche pilot script</h2><p>Create and produce new global English content without the retired 100-day story workflow.</p></div></div>
            <label className="studio-field"><span>Selected niche</span><input value={pilotNiche} onChange={(event) => setPilotNiche(event.target.value)} placeholder="e.g. AI workflow automation" /></label>
            <label className="studio-field"><span>Content angle</span><input value={pilotAngle} onChange={(event) => setPilotAngle(event.target.value)} placeholder="e.g. practical beginner walkthrough" /></label>
            <label className="studio-field"><span>Target audience</span><input value={pilotAudience} onChange={(event) => setPilotAudience(event.target.value)} /></label>
            <label className="studio-field"><span>Format</span><select value={pilotFormat} onChange={(event) => setPilotFormat(event.target.value as "short" | "long")}><option value="short">YouTube Short</option><option value="long">Long-form</option></select></label>
            <label className="studio-field"><span>Source ledger JSON (optional; claims without sources are marked for verification)</span><textarea rows={3} value={pilotSources} onChange={(event) => setPilotSources(event.target.value)} /></label>
            <button className="studio-generate" disabled={busy || !editorialReady || !pilotNiche.trim() || !pilotAngle.trim()} onClick={() => void queuePilotScript()}>Generate niche pilot script</button>
            {pilotDraft && <div className="studio-result">
              <strong>{pilotDraft.title}</strong><p>{pilotDraft.word_count} words · {pilotDraft.status}</p>
              <p>{pilotDraft.narration}</p>
              <strong>Visual beats</strong><ol>{pilotDraft.visual_beats.map((beat, index) => <li key={index}>{beat}</li>)}</ol>
              {pilotDraft.warnings?.map((warning, index) => <p key={index} className="studio-muted">{warning}</p>)}
              <button disabled={busy || pilotDraft.status === "approved-for-production"} onClick={() => void approvePilotScript()}>Approve script for production</button>
              <button className="studio-generate" disabled={busy || pilotDraft.status !== "approved-for-production" || !imageGenerationReady} onClick={() => void queuePilotProduction()}>Generate complete pilot video</button>
            </div>}
            {pilotProduction && <div className="studio-result"><strong>Latest production: {pilotProduction.status}</strong><p>{pilotProduction.scene_count} scenes · video {pilotProduction.video_available ? "available" : "not found"} · voiceover {pilotProduction.voiceover_available ? "available" : "not found"}</p>{pilotProduction.video_available && <video controls preload="metadata" style={{ width: "100%", maxWidth: 520, borderRadius: 12 }} src={"http://127.0.0.1:8765/api/projects/" + projectId + "/pilot-production/video"} />}{pilotProduction.render?.scene_timing && <>{pilotProduction.render.technical_check && <p className="studio-muted">Technical preflight: {pilotProduction.render.technical_check.verified ? "passed" : "not passed"} · {pilotProduction.render.technical_check.width}×{pilotProduction.render.technical_check.height} · {pilotProduction.render.technical_check.video_codec}/{pilotProduction.render.technical_check.audio_codec} · {pilotProduction.render.technical_check.duration_seconds.toFixed(1)}s</p>}{pilotProduction.sound_design && <p className="studio-muted">Scene sound design: {pilotProduction.sound_design.scene_profiles.join(" → ")}. {pilotProduction.sound_design.limitations}</p>}{pilotProduction.visual_direction && <><strong>Visual direction</strong><p className="studio-muted">{pilotProduction.visual_direction.style_bible}</p><ol>{pilotProduction.visual_direction.scenes.map((scene)=><li key={scene.scene_index}>Scene {scene.scene_index} · {scene.scene_type} · {scene.shot_framing}<p>{scene.description}</p><p className="studio-muted">Focus: {scene.visual_focus} · Composition: {scene.composition} · Camera: {scene.camera_movement}</p></li>)}</ol><p className="studio-muted">{pilotProduction.visual_direction.limitations}</p></>}<strong>Scene timeline</strong><ol>{pilotProduction.render.scene_timing.map((scene)=><li key={scene.scene_index}>Scene {scene.scene_index} · {scene.duration_seconds.toFixed(1)}s · {scene.camera_motion}<p>{scene.caption}</p></li>)}</ol><p className="studio-muted">{pilotProduction.render.timing_method}</p></>}
              {pilotProduction.warnings?.map((warning,index)=><p key={index} className="studio-muted">{warning}</p>)}</div>}
          </section>
          <section className="studio-panel">
            <div className="studio-panel-heading"><div><h2>Legacy Story Bible</h2><p>Retained for compatibility; niche pilot production does not use this workflow.</p></div><button disabled={busy || !apiConnected} onClick={() => void saveBible()}>Save Bible</button></div>
            {([
              ["setting", "World and setting", "Where and when does the story happen?"],
              ["protagonist", "Protagonist", "Appearance, clothing, abilities and limitations."],
              ["survival_rules", "Survival rules", "Food, water, shelter, injuries, weather and inventory."],
              ["tone_and_style", "Tone and style", "Grounded, cinematic, second-person narration."],
              ["continuity_notes", "Continuity notes", "Facts and unresolved mysteries that must persist."],
            ] as const).map(([key, label, placeholder]) => <label className="studio-field" key={key}><span>{label}</span><textarea value={bible[key]} placeholder={placeholder} onChange={(event) => setBible((current) => ({ ...current, [key]: event.target.value }))} rows={key === "continuity_notes" ? 3 : 2} /></label>)}
          </section>
          <section className="studio-panel">
            <div className="studio-panel-heading"><div><h2>Legacy 100-day workflow</h2><p>Retained for compatibility only. The active production path is the niche pilot workflow above.</p></div><div className="studio-actions"><label className="learning-brief-toggle"><input type="checkbox" checked={useLearningBrief} onChange={(event) => setUseLearningBrief(event.target.checked)} /> Use latest Analytics & Learning brief</label><button className="studio-generate" disabled={busy || !workerReady || !apiConnected} onClick={() => void generateBatch()}><Sparkles size={15} /> Generate batch {batch}</button><button className="studio-voice" disabled={busy || !voiceoverReady || days.length !== 10 || days.some((day) => day.status !== "approved")} onClick={() => void generateVoiceover()}>Create voiceover</button><button className="studio-voice" disabled={busy || !soundEffectsReady || !voiceoverReady || days.length !== 10 || days.some((day) => day.status !== "approved")} onClick={() => void generateSoundEffects()}>Add sound effects</button><button className="studio-voice" disabled={busy || !apiConnected || days.length !== 10 || days.some((day) => day.status !== "approved") || days.some((day) => !day.visual_prompts.length)} onClick={() => void buildShotLists()}>Build shot lists</button><button className="studio-voice" disabled={busy || !imageGenerationReady || !apiConnected || days.length !== 10 || days.some((day) => day.status !== "approved") || scenePlans.length !== 10} onClick={() => void generateImages()}>Generate images</button><button className="studio-voice" disabled={busy || !videoReady || !apiConnected || days.length !== 10 || days.some((day) => day.status !== "approved") || scenePlans.length !== 10 || scenePlans.some((plan) => plan.scenes.some((scene) => scene.asset_status !== "generated"))} onClick={() => void renderVideos()}>Render daily videos</button><button className="studio-voice" disabled={busy || !editorialReady || !apiConnected || days.length !== 10 || days.some((day) => day.status !== "approved")} onClick={() => void queueEditorial("short-script")}>Write batch Short script</button><button className="studio-voice" disabled={busy || !editorialReady || !apiConnected || !allDaysApproved} onClick={() => void queueEditorial("long-script")}>Write 8–10 min film script</button></div></div>
            <div className="batch-grid">{Array.from({ length: 10 }, (_, index) => index + 1).map((number) => <button key={number} className={batch === number ? "batch-button active" : "batch-button"} onClick={() => setBatch(number)}>Batch {number}<small>Days {(number - 1) * 10 + 1}–{number * 10}</small></button>)}</div>
            {scenePlans.length > 0 && <div className="studio-scene-plans"><div className="studio-scene-heading"><strong>Shot lists · Batch {batch}</strong><span>{scenePlans.reduce((sum, plan) => sum + plan.scene_count, 0)} scenes planned</span></div>{scenePlans.map((plan) => <details key={plan.day_number}><summary>Day {String(plan.day_number).padStart(2, "0")} · {plan.title} <small>{plan.scene_count} shots · {Math.round(plan.estimated_duration_seconds)} sec</small></summary><div className="studio-scene-list">{plan.scenes.map((scene) => <article key={scene.scene_id}><div><b>Shot {scene.scene_number} · {scene.shot_type}</b><small>{scene.duration_seconds}s · {scene.sound_cue} · {scene.transition} · {scene.asset_status === "generated" ? "image ready" : "image pending"}</small></div>{scene.image_file && <img className="studio-scene-image" src={"http://127.0.0.1:8765/api/projects/" + projectId + "/images/" + scene.image_file + "?batch=" + batch} alt={"Generated image for " + scene.scene_id} loading="lazy" />}<p>{scene.visual_prompt}</p><p className="studio-scene-narration">{scene.narration_segment}</p></article>)}</div></details>)}</div>}
            {renderedVideos.length > 0 && <div className="studio-scene-plans"><div className="studio-scene-heading"><strong>Rendered vertical clips · Batch {batch}</strong><span>{renderedVideos.length} / 10 ready</span></div>{renderedVideos.map((item) => <article className="studio-video-item" key={item.day_number}><strong>Day {String(item.day_number).padStart(2, "0")} · {Math.round(item.duration_seconds || 0)} sec</strong><video controls preload="none" src={"http://127.0.0.1:8765/api/projects/" + projectId + "/videos/" + item.video_file + "?batch=" + batch} /><a href={"http://127.0.0.1:8765/api/projects/" + projectId + "/videos/" + item.video_file + "?batch=" + batch} target="_blank" rel="noreferrer">Open MP4</a><small>Subtitle file: {item.subtitle_file}</small></article>)}</div>}
            {(shortScript || longScript) && <div className="studio-editorial-grid">
              {shortScript && <article className="studio-editorial-card"><div className="studio-scene-heading"><strong>Batch {batch} · Short script</strong><span>{shortScript.word_count} words · ~{shortScript.estimated_duration_seconds}s</span></div><h3>{shortScript.title}</h3><p>{shortScript.narration}</p><details><summary>Visual beats ({shortScript.visual_beats.length})</summary><ul>{shortScript.visual_beats.map((beat, index) => <li key={index}>{beat}</li>)}</ul></details><button className="studio-voice" disabled={busy} onClick={() => void queueEditorialVoiceover("short")}>Generate Short voiceover</button>{shortVoiceUrl && <audio controls preload="none" src={shortVoiceUrl} />}<button className="studio-voice" disabled={busy || !videoAssemblyReady || !shortVoiceUrl || scenePlans.length !== 10 || scenePlans.some((plan) => !plan.scenes.some((scene) => scene.asset_status === "generated"))} onClick={() => void queueEditorialVideo("short")}>Assemble final batch Short</button>{shortVideoUrl && <video className="studio-final-video" controls preload="none" src={shortVideoUrl} />} {shortVideoUrl && <a className="studio-download-link" href={shortVideoUrl} target="_blank" rel="noreferrer">Open final Short MP4</a>}</article>}
              {longScript && <article className="studio-editorial-card"><div className="studio-scene-heading"><strong>Full 100-day film script</strong><span>{longScript.word_count} words · ~{Math.round(longScript.estimated_duration_seconds / 60)} min</span></div><h3>{longScript.title}</h3><p>{longScript.narration}</p><details><summary>Visual beats ({longScript.visual_beats.length})</summary><ul>{longScript.visual_beats.map((beat, index) => <li key={index}>{beat}</li>)}</ul></details><button className="studio-voice" disabled={busy} onClick={() => void queueEditorialVoiceover("long")}>Generate film voiceover</button>{longVoiceUrl && <audio controls preload="none" src={longVoiceUrl} />}<button className="studio-voice" disabled={busy || !videoAssemblyReady || !longVoiceUrl || !allDaysApproved} onClick={() => void queueEditorialVideo("long")}>Assemble 8–10 min film</button>{longVideoUrl && <video className="studio-final-video" controls preload="none" src={longVideoUrl} />} {longVideoUrl && <a className="studio-download-link" href={longVideoUrl} target="_blank" rel="noreferrer">Open final film MP4</a>}</article>}
            </div>}
            <div className="studio-audio-controls">
              <div><label htmlFor="voice-gain">Narration level <strong>{Math.round(voiceGain * 100)}%</strong></label><input id="voice-gain" type="range" min="0.5" max="1.25" step="0.05" value={voiceGain} onChange={(event) => { const value = Number(event.target.value); setVoiceGain(value); setEffectsGain((current) => Math.min(current, Math.round(value * 0.35 * 100) / 100)); }} /></div>
              <div><label htmlFor="effects-gain">Sound effects level <strong>{Math.round(effectsGain * 100)}%</strong></label><input id="effects-gain" type="range" min="0.02" max={Math.max(0.02, Math.min(0.35, voiceGain * 0.35))} step="0.01" value={Math.min(effectsGain, voiceGain * 0.35)} onChange={(event) => setEffectsGain(Number(event.target.value))} /></div>
              <small>Safety mix: effects cannot exceed 35% of narration gain and are ducked automatically while speech is detected.</small>
            </div>
            {jobState && <div className="studio-job"><div><strong>Generation job</strong><span>{jobState.status} · {jobState.progress}%</span></div><div className="studio-job-track"><i style={{ width: jobState.progress + "%" }} /></div>{jobState.error_message && <small>{jobState.error_message}</small>}</div>}
            <div className="studio-days">{days.map((day) => <article className="studio-day" key={day.day_number}><div><span>DAY {String(day.day_number).padStart(2, "0")}</span><strong>{day.title || "Untitled day"}</strong><small>{day.status} · {day.visual_prompts.length} visual prompts</small><button className="studio-review" disabled={busy} onClick={() => void setDayStatus(day, day.status === "approved" ? "review" : "approved")}>{day.status === "approved" ? "Undo approval" : "Approve"}</button></div><p>{day.narration}</p></article>)}{!days.length && <div className="studio-muted">No saved days in this batch yet. Complete the Story Bible, save it, then generate.</div>}</div>
          </section>
        </>}
      </div>
    </div>
  </section>;
}




type CompetitorVideo = { video_id: string; title: string; channel_title: string; published_at: string; views: number; likes: number | null; comments: number | null; duration_seconds: number; views_per_day: number | null; engagement_rate: number | null; url: string; matched_queries: string[] };
type CompetitorResult = { id: string; queries: string[]; created_at: string; videos: CompetitorVideo[]; summary: { video_count: number; channel_count: number; median_views: number; top_keywords: Array<{ word: string; count: number }>; note: string } };

function ProductionWorkspace() {
  return <section className="studio-panel">
    <div className="studio-panel-heading"><div><h2>Content production</h2><p>The production pipeline is being redesigned around the selected channel niche.</p></div><span className="system-badge"><span /> NICHE-LED WORKFLOW</span></div>
    <div className="studio-editorial-card">
      <strong>Production is intentionally waiting for niche validation.</strong>
      <p className="studio-muted">The previous 100-day survival-story workflow is retired from the active interface. Once the research phase identifies and validates a channel niche, this workspace will generate both Shorts and long-form concepts, scripts, visuals, voiceovers and edits tailored to that audience.</p>
      <p className="studio-muted">No old story batches will be generated from this workspace.</p>
    </div>
  </section>;
}

type NicheCandidate = {
  id: string; name: string; query: string; video_count: number;
  evidence: { provisional_score: number | null; confidence: string; components: Record<string, number | null>; limitations: string[]; sample_quality?: { sample_size: number; distinct_channels: number; date_coverage_percent: number; views_per_day_coverage_percent: number; confidence_rule: string } };
  commercial_signals?: { sample_size: number; videos_with_description: number; disclosure_marker_video_counts: Record<string, number>; commercial_language_video_counts: Record<string, number>; warning: string };
  scan_consistency?: { observations: number; previous_scans_used: number; median_exploratory_score: number | null; score_range: number | null; repeatability: string; ranking_score: number | null; warning: string };
  opportunity_assessment?: { exploratory_score: number | null; status: string; component_count: number; available_weight_percent: number; components: Record<string, { score: number; weight_percent: number; basis: string }>; missing_components: string[]; interpretation: string; scoring_rule: string };
  production_feasibility?: { sample_size: number; dated_video_count: number; date_coverage_percent: number | null; videos_published_last_90_days: number; videos_published_last_180_days: number; active_publication_months_last_180_days: number; distinct_channels: number; top_three_channel_sample_share_percent: number | null; description_coverage_percent: number | null; duration_coverage_percent: number | null; interpretation: string };
  videos: Array<{ video_id: string; title: string; channel_title: string; views: number; views_per_day: number | null; duration_seconds?: number | null; url: string }>;
};
type IndependentTrend = {
  id?: string; source: string; metric: string; period_start: string; period_end: string;
  topics: Array<{ id: string; name: string; status: string; latest_three_months_vs_previous_three_percent: number | null; latest_three_months_year_over_year_percent: number | null; monthly_pageviews: Array<{ month: string; views: number | null }> }>;
  methodology: { interpretation: string; limitations: string[] };
};
type MarketOutlook = {
  status: string;
  niche_scan_created_at: string | null;
  previous_niche_scan_created_at: string | null;
  trend_scan_created_at: string | null;
  candidate_count: number;
  candidates: Array<{
    id: string; name: string; exploratory_score: number | null;
    previous_exploratory_score: number | null; youtube_score_change_points: number | null;
    youtube_sample_direction: string; independent_attention_change_percent: number | null;
    independent_attention_year_over_year_percent: number | null; independent_attention_direction: string;
    cross_source_alignment: string; evidence_confidence: string; sample_consistency: string; warnings: string[];
  }>;
  methodology: { rule: string; limitations: string[] };
};
type NicheDecisionBrief = {
  status: string; created_from_saved_research_only: boolean; youtube_quota_used: number; first_pass_created_at: string | null; candidate_count: number;
  candidates: Array<{
    id: string; name: string; status: string; first_pass_score: number | null; first_pass_confidence: string;
    first_pass_video_count: number; first_pass_distinct_channels: number; deep_dive_score: number | null;
    deep_dive_confidence: string; deep_dive_video_count: number; sub_niche_score: number | null;
    sub_niche_confidence: string; independent_attention_change_percent: number | null;
    reasons: string[]; evidence_gaps: string[]; next_action: string;
  }>;
  methodology: { rule: string; limitations: string[] };
};
type EditorialAudit = {
  status: string; title: string; content_format: string; word_count: number;
  sentence_count: number; average_sentence_words: number;
  checks: Array<{id:string;status:string;detail:string}>;
  source_errors: string[]; claim_errors: string[];
  repeated_terms: Array<{word:string;count:number}>;
  source_count: number; claim_count: number; limitations: string[];
};
type PilotBlueprint = {
  status: string; niche_name: string; sub_niche_phrase: string;
  sample: { video_count: number; distinct_channels: number; median_views_per_day: number | null; evidence_confidence: string;
    recurring_title_terms: Array<{ term: string; video_count: number }>; sampled_channels: Array<{ channel: string; sampled_videos: number }>;
    format_length_evidence: { sampled_videos_under_or_equal_180_seconds: number; sampled_videos_over_180_seconds: number; videos_without_duration: number; note: string } };
  pilot_design: { duration_days: number; shorts_count: number; long_form_count: number; concepts: Array<{id:string;angle:string;working_title:string;shorts_execution:string;long_execution:string;description:string}>; sequence: string[] };
  risk_checks: string[]; methodology: { source: string; youtube_quota_used: number; limitations: string[] };
};
type NicheScan = {
  id: string; created_at: string; market: string; language: string; formats: string[];
  candidate_count: number; video_count: number; candidates: NicheCandidate[];
  methodology: { quota_warning: string; status: string };
  next_research_needed: string[];
};

function NicheIntelligence({ apiConnected, onNotice }: { apiConnected: boolean; onNotice: (message: string) => void }) {
  const [scan, setScan] = useState<NicheScan | null>(null);
  const [history, setHistory] = useState<Array<{ id: string; created_at: string; result: NicheScan & { scan_type?: string; niche_name?: string } }>>([]);
  const [busy, setBusy] = useState(false);
  const [deepBusy, setDeepBusy] = useState<string | null>(null);
  const [deepDive, setDeepDive] = useState<any>(null);
  const [subNiche, setSubNiche] = useState<any>(null);
  const [subNicheBusy, setSubNicheBusy] = useState<string | null>(null);
  const [trends, setTrends] = useState<IndependentTrend | null>(null);
  const [trendBusy, setTrendBusy] = useState(false);
  const [trendHistory, setTrendHistory] = useState<Array<{ id: string; created_at: string; result: IndependentTrend }>>([]);
  const [marketOutlook, setMarketOutlook] = useState<MarketOutlook | null>(null);
  const [outlookBusy, setOutlookBusy] = useState(false);
  const [decisionBrief, setDecisionBrief] = useState<NicheDecisionBrief | null>(null);
  const [decisionBusy, setDecisionBusy] = useState(false);
  const [pilotBlueprint, setPilotBlueprint] = useState<PilotBlueprint | null>(null);
  const [auditTitle, setAuditTitle] = useState("");
  const [auditNarration, setAuditNarration] = useState("");
  const [auditFormat, setAuditFormat] = useState<"short" | "long">("long");
  const [auditSources, setAuditSources] = useState('[{"id":"s1","title":"Source title","url":"https://example.com"}]');
  const [auditClaims, setAuditClaims] = useState('[{"statement":"Claim to verify","source_ids":["s1"]}]');
  const [editorialAudit, setEditorialAudit] = useState<EditorialAudit | null>(null);
  const [auditBusy, setAuditBusy] = useState(false);
  const [pilotBusy, setPilotBusy] = useState(false);

  const loadHistory = async () => {
    if (!apiConnected) return;
    try {
      const response = await fetch("http://127.0.0.1:8765/api/intelligence/niches/history?limit=10");
      if (!response.ok) throw new Error("Could not load niche research history");
      const data = await response.json() as { items: typeof history };
      setHistory(data.items);
      if (!scan && data.items.length) {
        const firstPass = data.items.find((item) => item.result.scan_type !== "deep-dive");
        if (firstPass) setScan({ ...firstPass.result, id: firstPass.id, created_at: firstPass.created_at });
      }
      if (!deepDive) {
        const latestDeepDive = data.items.find((item) => item.result.scan_type === "deep-dive");
        if (latestDeepDive) setDeepDive({ ...latestDeepDive.result, id: latestDeepDive.id, created_at: latestDeepDive.created_at });
      }
      if (!subNiche) {
        const latestSubNiche = data.items.find((item) => item.result.scan_type === "sub-niche");
        if (latestSubNiche) setSubNiche({ ...latestSubNiche.result, id: latestSubNiche.id, created_at: latestSubNiche.created_at });
      }
    } catch { onNotice("Could not load niche research history."); }
  };
  const loadTrendHistory = async () => {
    if (!apiConnected) return;
    try {
      const response = await fetch("http://127.0.0.1:8765/api/intelligence/trends/history?limit=20");
      if (!response.ok) throw new Error("Could not load independent trend history");
      const data = await response.json() as { items: typeof trendHistory };
      setTrendHistory(data.items);
      if (!trends && data.items.length) setTrends({ ...data.items[0].result, id: data.items[0].id });
    } catch { onNotice("Could not load independent trend history."); }
  };
  useEffect(() => { void loadHistory(); void loadTrendHistory(); }, [apiConnected]);

  const runScan = async () => {
    setBusy(true);
    try {
      const response = await fetch("http://127.0.0.1:8765/api/intelligence/niches/discover?max_results=5", { method: "POST" });
      const data = await response.json() as NicheScan & { detail?: string };
      if (!response.ok) throw new Error(data.detail || "Niche discovery failed");
      setScan(data);
      await loadHistory();
      onNotice("First-pass niche scan completed and saved. These are exploratory signals, not a final niche decision.");
    } catch (error) { onNotice(error instanceof Error ? error.message : "Niche discovery failed."); }
    finally { setBusy(false); }
  };

  const loadIndependentTrends = async () => {
    setTrendBusy(true);
    try {
      const response = await fetch("http://127.0.0.1:8765/api/intelligence/trends?months=24");
      const data = await response.json() as IndependentTrend & { detail?: string };
      if (!response.ok) throw new Error(data.detail || "Independent trend collection failed");
      setTrends(data);
      await loadTrendHistory();
      onNotice("Independent attention-proxy data loaded and saved. It is not a YouTube demand or revenue measurement.");
    } catch (error) { onNotice(error instanceof Error ? error.message : "Independent trend collection failed."); }
    finally { setTrendBusy(false); }
  };

  const loadMarketOutlook = async () => {
    setOutlookBusy(true);
    try {
      const response = await fetch("http://127.0.0.1:8765/api/intelligence/market-outlook");
      const data = await response.json() as MarketOutlook & { detail?: string };
      if (!response.ok) throw new Error(data.detail || "Market outlook failed");
      setMarketOutlook(data);
      onNotice(data.status === "available" ? "Cross-source market outlook assembled from saved research; no new API quota was used." : "Market outlook is incomplete. Run and save both research sources first.");
    } catch (error) { onNotice(error instanceof Error ? error.message : "Market outlook failed."); }
    finally { setOutlookBusy(false); }
  };

  const loadDecisionBrief = async () => {
    setDecisionBusy(true);
    try {
      const response = await fetch("http://127.0.0.1:8765/api/intelligence/decision-brief");
      const data = await response.json() as NicheDecisionBrief & { detail?: string };
      if (!response.ok) throw new Error(data.detail || "Niche decision brief failed");
      setDecisionBrief(data);
      onNotice(data.status === "available" ? "Niche research queue built from saved evidence; no YouTube quota was used." : "No first-pass niche scan is saved yet.");
    } catch (error) { onNotice(error instanceof Error ? error.message : "Niche decision brief failed."); }
    finally { setDecisionBusy(false); }
  };

  const runEditorialAudit = async () => {
    setAuditBusy(true);
    try {
      const response = await fetch("http://127.0.0.1:8765/api/editorial/audit", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: auditTitle, narration: auditNarration, content_format: auditFormat,
          sources: JSON.parse(auditSources), claims: JSON.parse(auditClaims) })
      });
      const data = await response.json() as EditorialAudit & { detail?: string };
      if (!response.ok) throw new Error(data.detail || "Editorial audit failed");
      setEditorialAudit(data);
      onNotice("Editorial structure and source traceability audit completed. Human fact-checking is still required.");
    } catch (error) { onNotice(error instanceof Error ? error.message : "Check the source and claim JSON."); }
    finally { setAuditBusy(false); }
  };

  const loadPilotBlueprint = async (nicheId: string, phrase: string) => {
    setPilotBusy(true);
    try {
      const params = new URLSearchParams({ niche_id: nicheId, phrase });
      const response = await fetch("http://127.0.0.1:8765/api/intelligence/pilot-blueprint?" + params.toString());
      const data = await response.json() as PilotBlueprint & { detail?: string };
      if (!response.ok) throw new Error(data.detail || "Pilot blueprint failed");
      setPilotBlueprint(data);
      onNotice("A 14-day creator-side pilot blueprint was built from saved research; no new YouTube quota was used.");
    } catch (error) { onNotice(error instanceof Error ? error.message : "Pilot blueprint failed."); }
    finally { setPilotBusy(false); }
  };

  const runDeepDive = async (nicheId: string) => {
    setDeepBusy(nicheId);
    try {
      const response = await fetch("http://127.0.0.1:8765/api/intelligence/niches/" + nicheId + "/deep-dive?max_results=10", { method: "POST" });
      const data = await response.json() as any;
      if (!response.ok) throw new Error(data.detail || "Niche deep dive failed");
      setDeepDive(data);
      await loadHistory();
      onNotice("Second-stage research completed: " + data.query_count + " query variants and " + data.unique_video_count + " unique videos.");
    } catch (error) { onNotice(error instanceof Error ? error.message : "Niche deep dive failed."); }
    finally { setDeepBusy(null); }
  };

  const runSubNiche = async (nicheId: string, phrase: string) => {
    setSubNicheBusy(phrase);
    try {
      const params = new URLSearchParams({ phrase, max_results: "10" });
      const response = await fetch("http://127.0.0.1:8765/api/intelligence/niches/" + nicheId + "/sub-niche?" + params.toString(), { method: "POST" });
      const data = await response.json() as any;
      if (!response.ok) throw new Error(data.detail || "Sub-niche research failed");
      setSubNiche(data);
      await loadHistory();
      onNotice("Sub-niche test saved: " + data.unique_video_count + " unique videos across " + data.query_count + " query variants. Treat as exploratory evidence.");
    } catch (error) { onNotice(error instanceof Error ? error.message : "Sub-niche research failed."); }
    finally { setSubNicheBusy(null); }
  };
  const fmt = (value: number | null | undefined) => value === null || value === undefined ? "—" : value.toLocaleString(undefined, { maximumFractionDigits: 1 });
  return <section className="studio-panel competitor-workspace">
    <div className="studio-panel-heading"><div><h2>Niche intelligence</h2><p>Explore global English-language opportunities for Shorts and long-form video.</p></div><span className="system-badge"><span /> {apiConnected ? "LOCAL API READY" : "API OFFLINE"}</span></div>
    <p className="studio-muted">The first pass compares ten broad niche hypotheses using public YouTube search and video statistics. It does not lock the channel into a niche. Results are view-ranked and therefore biased; no competitor revenue, RPM, retention or CTR is inferred.</p>
    {!apiConnected ? <p className="studio-muted">Start the local API and connect YouTube in Settings before running discovery.</p> : <>
      <div className="studio-actions"><button className="studio-generate" disabled={busy} onClick={() => void runScan()}><Target size={15} /> {busy ? "Scanning 10 niche hypotheses..." : "Run first-pass niche scan"}</button><button className="studio-voice" disabled={busy} onClick={() => void loadHistory()}>Refresh history</button></div>
      <p className="studio-muted">Quota note: this first pass makes up to 10 YouTube search requests (typically 1,000 quota units), plus video-stat enrichment. Do not run repeatedly without a reason.</p>
      <div className="studio-actions"><button className="studio-voice" disabled={trendBusy} onClick={() => void loadIndependentTrends()}>{trendBusy ? "Loading independent trend data..." : "Load independent trend signals"}</button></div>
      <p className="studio-muted">This source uses monthly English Wikipedia article pageviews as an independent public-attention proxy. It does not measure YouTube search demand, buyer intent, or revenue.</p>
      <div className="studio-actions"><button className="studio-generate" disabled={outlookBusy} onClick={() => void loadMarketOutlook()}>{outlookBusy ? "Building market outlook..." : "Build cross-source market outlook"}</button></div>
      <p className="studio-muted">Combines already-saved YouTube niche scans with independent attention history. This does not trigger new searches or consume YouTube quota, and deliberately does not blend unlike metrics into one score.</p>
      {marketOutlook && <div className="studio-editorial-card">
        <strong>Cross-source market outlook · {marketOutlook.status}</strong>
        <p className="studio-muted">YouTube samples: {marketOutlook.niche_scan_created_at ? new Date(marketOutlook.niche_scan_created_at).toLocaleString() : "not available"} · Independent attention: {marketOutlook.trend_scan_created_at ? new Date(marketOutlook.trend_scan_created_at).toLocaleString() : "not available"}</p>
        <div className="competitor-video-list">{marketOutlook.candidates.map((item) => <div className="competitor-video" key={item.id}>
          <div className="competitor-video-main"><strong>{item.name}</strong><span>{item.cross_source_alignment.replaceAll("-", " ")} · YouTube sample {item.youtube_sample_direction.replaceAll("-", " ")} · Wikipedia attention {item.independent_attention_direction.replaceAll("-", " ")}</span><small>Exploratory score: {fmt(item.exploratory_score)} · prior: {fmt(item.previous_exploratory_score)} · change: {fmt(item.youtube_score_change_points)} points</small><small>Attention proxy: {item.independent_attention_change_percent == null ? "—" : (item.independent_attention_change_percent > 0 ? "+" : "") + item.independent_attention_change_percent + "%"} recent · {item.independent_attention_year_over_year_percent == null ? "—" : (item.independent_attention_year_over_year_percent > 0 ? "+" : "") + item.independent_attention_year_over_year_percent + "%"} year over year</small><small>Evidence quality: {item.evidence_confidence} · sample consistency: {item.sample_consistency}</small></div>
        </div>)}</div>
        <p className="studio-muted">{marketOutlook.methodology.rule}</p>
        <small>{marketOutlook.methodology.limitations.join(" ")}</small>
      </div>}

      <div className="studio-actions"><button className="studio-generate" disabled={decisionBusy} onClick={() => void loadDecisionBrief()}>{decisionBusy ? "Building evidence-based research queue..." : "Build niche decision brief"}</button></div>
      <p className="studio-muted">Ranks the next research action from saved scans only. It does not choose a niche, estimate revenue, or consume YouTube quota.</p>
      {subNiche?.scan_type === "sub-niche" && subNiche?.niche_id && subNiche?.sub_niche_phrase && <div className="studio-actions"><button className="studio-generate" disabled={pilotBusy} onClick={() => void loadPilotBlueprint(subNiche.niche_id, subNiche.sub_niche_phrase)}>{pilotBusy ? "Building pilot blueprint..." : "Build 14-day creator pilot from latest sub-niche test"}</button></div>}
      <div className="studio-editorial-card">
        <strong>Editorial pre-production quality gate</strong>
        <p className="studio-muted">Paste a draft and attach source records to check structure and claim-to-source traceability before voiceover or editing.</p>
        <label>Working title</label><input value={auditTitle} onChange={(event) => setAuditTitle(event.target.value)} placeholder="Video title" />
        <label>Format</label><select value={auditFormat} onChange={(event) => setAuditFormat(event.target.value as "short" | "long")}><option value="short">Short</option><option value="long">Long-form</option></select>
        <label>English narration</label><textarea value={auditNarration} onChange={(event) => setAuditNarration(event.target.value)} rows={7} placeholder="Paste the narration draft here..." />
        <label>Sources JSON (HTTPS URLs)</label><textarea value={auditSources} onChange={(event) => setAuditSources(event.target.value)} rows={3} />
        <label>Claims JSON (each claim references source IDs)</label><textarea value={auditClaims} onChange={(event) => setAuditClaims(event.target.value)} rows={3} />
        <div className="studio-actions"><button className="studio-generate" disabled={auditBusy || !auditTitle.trim() || !auditNarration.trim()} onClick={() => void runEditorialAudit()}>{auditBusy ? "Auditing..." : "Run editorial quality gate"}</button></div>
        {editorialAudit && <div><strong>Audit result: {editorialAudit.status}</strong><p>{editorialAudit.word_count} words · {editorialAudit.sentence_count} sentences · average {editorialAudit.average_sentence_words} words per sentence</p>
          {editorialAudit.checks.map((check) => <p key={check.id}><b>{check.status.toUpperCase()} · {check.id.replaceAll("_"," ")}</b> — {check.detail}</p>)}
          {editorialAudit.source_errors.map((item, index) => <p key={"s"+index}>{item}</p>)}
          {editorialAudit.claim_errors.map((item, index) => <p key={"c"+index}>{item}</p>)}
          <small>{editorialAudit.limitations.join(" ")}</small>
        </div>}
      </div>
      {pilotBlueprint && <div className="studio-editorial-card">
        <strong>Creator-side pilot blueprint · {pilotBlueprint.niche_name} / {pilotBlueprint.sub_niche_phrase}</strong>
        <p className="studio-muted">{pilotBlueprint.status} · {pilotBlueprint.sample.video_count} sampled videos · {pilotBlueprint.sample.distinct_channels} channels · median {fmt(pilotBlueprint.sample.median_views_per_day)} views/day · {pilotBlueprint.sample.evidence_confidence} evidence</p>
        <p><b>Format-length sample:</b> {pilotBlueprint.sample.format_length_evidence.sampled_videos_under_or_equal_180_seconds} videos ≤180s · {pilotBlueprint.sample.format_length_evidence.sampled_videos_over_180_seconds} over 180s · {pilotBlueprint.sample.format_length_evidence.videos_without_duration} without duration.</p>
        <small>{pilotBlueprint.sample.format_length_evidence.note}</small>
        <p><b>14-day test:</b> 3 Shorts + 2 long-form pilots. This is a production experiment, not a performance forecast.</p>
        <div className="competitor-video-list">{pilotBlueprint.pilot_design.concepts.map((item) => <article className="competitor-video" key={item.id}><div className="competitor-video-main"><strong>{item.angle}</strong><span>{item.working_title}</span><small>{item.description}</small><small>Short: {item.shorts_execution}</small><small>Long: {item.long_execution}</small></div></article>)}</div>
        <b>Execution sequence</b><ol>{pilotBlueprint.pilot_design.sequence.map((item) => <li key={item}>{item}</li>)}</ol>
        <b>Risk checks</b><ul>{pilotBlueprint.risk_checks.map((item) => <li key={item}>{item}</li>)}</ul>
        <small>{pilotBlueprint.methodology.limitations.join(" ")}</small>
      </div>}
      {decisionBrief && <div className="studio-editorial-card">
        <strong>Niche decision brief · {decisionBrief.status} · {decisionBrief.candidate_count} candidates</strong>
        <p className="studio-muted">Built from saved research only · YouTube quota used: {decisionBrief.youtube_quota_used} · latest first-pass: {decisionBrief.first_pass_created_at ? new Date(decisionBrief.first_pass_created_at).toLocaleString() : "not available"}.</p>
        <div className="competitor-video-list">{decisionBrief.candidates.map((item, index) => <article className="competitor-video" key={item.id}>
          <div className="competitor-video-main">
            <strong>{index + 1}. {item.name} · {item.status.replaceAll("-", " ")}</strong>
            <span>First pass: {fmt(item.first_pass_score)} / 100 · {item.first_pass_confidence} confidence · {item.first_pass_distinct_channels} channels</span>
            <small>Deep dive: {item.deep_dive_video_count ? item.deep_dive_video_count + " videos · " + fmt(item.deep_dive_score) + " score · " + item.deep_dive_confidence : "not run"} · Sub-niche: {item.sub_niche_score == null ? "not tested" : fmt(item.sub_niche_score) + " / 100 · " + item.sub_niche_confidence}</small>
            <small>Independent attention proxy: {item.independent_attention_change_percent == null ? "not available" : (item.independent_attention_change_percent > 0 ? "+" : "") + item.independent_attention_change_percent + "%"}</small>
            <p>{item.next_action}</p>
            <small><b>Evidence gaps:</b> {item.evidence_gaps.length ? item.evidence_gaps.join(" · ") : "No listed gaps at this stage; creator-side validation is still required."}</small>
          </div>
        </article>)}</div>
        <p className="studio-muted">{decisionBrief.methodology.rule}</p>
        <small>{decisionBrief.methodology.limitations.join(" ")}</small>
      </div>}
      {trends && <div className="studio-editorial-card">
        <strong>Independent attention proxy · {trends.period_start} to {trends.period_end}</strong>
        <p className="studio-muted">{trends.methodology.interpretation}</p>
        <div className="competitor-video-list">{trends.topics.map((topic) => <div className="competitor-video" key={topic.id}>
          <div className="competitor-video-main"><strong>{topic.name}</strong><span>{topic.status === "available" ? "Wikipedia pageview series available" : "Data unavailable from source"}</span></div>
          <div className="competitor-video-stats"><strong>{topic.latest_three_months_vs_previous_three_percent == null ? "—" : (topic.latest_three_months_vs_previous_three_percent > 0 ? "+" : "") + topic.latest_three_months_vs_previous_three_percent + "%"}</strong><span>latest 3 months vs previous 3</span><strong>{topic.latest_three_months_year_over_year_percent == null ? "—" : (topic.latest_three_months_year_over_year_percent > 0 ? "+" : "") + topic.latest_three_months_year_over_year_percent + "%"}</strong><span>year over year</span></div>
        </div>)}</div>
        <small>{trends.methodology.limitations.join(" ")}</small>
      </div>}
      {trendHistory.length > 0 && <div className="competitor-history"><strong>Saved independent trend scans</strong>{trendHistory.map((item) => <button key={item.id} onClick={() => setTrends({ ...item.result, id: item.id })}>Wikipedia attention proxy · {new Date(item.created_at).toLocaleString()} <span>{item.result.period_start} – {item.result.period_end}</span></button>)}</div>}
      {history.length > 0 && <div className="competitor-history"><strong>Saved scans</strong>{history.map((item) => <button key={item.id} onClick={() => item.result.scan_type === "deep-dive" ? setDeepDive({ ...item.result, id: item.id, created_at: item.created_at }) : item.result.scan_type === "sub-niche" ? setSubNiche({ ...item.result, id: item.id, created_at: item.created_at }) : setScan({ ...item.result, id: item.id, created_at: item.created_at })}>{item.result.scan_type === "deep-dive" ? "Deep dive · " + (item.result.niche_name || "Niche") : "First-pass scan"} · {new Date(item.created_at).toLocaleString()} <span>{item.result.scan_type === "deep-dive" ? "5 query variants" : (item.result.candidate_count || 0) + " candidates"}</span></button>)}</div>}
      {scan && <>
        <div className="competitor-summary-grid">
          <article className="studio-editorial-card"><small>Niche hypotheses</small><h3>{scan.candidate_count}</h3></article>
          <article className="studio-editorial-card"><small>Public videos sampled</small><h3>{scan.video_count}</h3></article>
          <article className="studio-editorial-card"><small>Market / language</small><h3>Global · EN</h3></article>
        </div>
        <div className="competitor-results-heading"><h3>Exploratory ranking</h3><span>Not a final selection</span></div>
        <div className="competitor-video-list">{scan.candidates.map((item, index) => <article className="competitor-video" key={item.id}>
          <div className="competitor-video-main"><strong>{index + 1}. {item.name}</strong><span>Sample: {item.video_count} videos · Confidence: {item.evidence.confidence} · {item.evidence.sample_quality?.distinct_channels ?? 0} channels</span><small>{item.evidence.sample_quality ? `Date coverage ${item.evidence.sample_quality.date_coverage_percent}% · views/day coverage ${item.evidence.sample_quality.views_per_day_coverage_percent}%` : "Sample coverage unavailable"}</small><small>{item.evidence.limitations[0]}</small><small>Commercial-language sample: {item.commercial_signals?.videos_with_description ?? 0}/{item.commercial_signals?.sample_size ?? 0} descriptions · sponsorship markers {item.commercial_signals?.disclosure_marker_video_counts?.sponsorship ?? 0} · affiliate markers {item.commercial_signals?.disclosure_marker_video_counts?.affiliate ?? 0} · product/service terms {item.commercial_signals?.commercial_language_video_counts?.product_or_service ?? 0}</small>
          <small>Content supply sample: {item.production_feasibility?.videos_published_last_90_days ?? 0} videos in last 90 days · {item.production_feasibility?.active_publication_months_last_180_days ?? 0}/6 active months · {item.production_feasibility?.distinct_channels ?? 0} channels · top 3 channel share {item.production_feasibility?.top_three_channel_sample_share_percent ?? "n/a"}%</small>
          <small>Exploratory opportunity score: {fmt(item.opportunity_assessment?.exploratory_score)} / 100 · {item.opportunity_assessment?.component_count ?? 0}/5 evidence dimensions · {item.opportunity_assessment?.available_weight_percent ?? 0}% weight covered · {item.opportunity_assessment?.status ?? "not assessed"}</small>
          <small>Repeatability-aware ranking: {fmt(item.scan_consistency?.ranking_score)} / 100 · {item.scan_consistency?.observations ?? 0} observed scans · {item.scan_consistency?.repeatability ?? "not assessed"} · score range {fmt(item.scan_consistency?.score_range)}</small></div>
          <div className="competitor-video-stats"><strong>{fmt(item.evidence.provisional_score)}</strong><span>provisional signal / 100</span><strong>{fmt(item.evidence.components.median_public_views_per_day)}</strong><span>median views/day</span></div>
          {item.videos.slice(0, 3).map((video) => <div className="competitor-video-main" key={video.video_id}><a href={video.url} target="_blank" rel="noreferrer">{video.title}</a><span>{video.channel_title} · {fmt(video.views)} views · {fmt(video.views_per_day)} views/day · {video.duration_seconds == null ? "duration n/a" : Math.floor(video.duration_seconds / 60) + "m " + (video.duration_seconds % 60) + "s"}</span></div>)}
          <div className="studio-actions"><button className="studio-voice" disabled={busy || deepBusy !== null} onClick={() => void runDeepDive(item.id)}>{deepBusy === item.id ? "Running five query variants..." : "Deep-dive this niche"}</button></div>
        </article>)}</div>
      {deepDive && <div className="studio-editorial-card">
        <strong>Second-stage research: {deepDive.niche_name}</strong>
        <p className="studio-muted">{deepDive.unique_video_count} unique public videos across {deepDive.query_count} query variants. Provisional signal: {fmt(deepDive.evidence?.provisional_score)} / 100 ({deepDive.evidence?.confidence} confidence).</p>
        <p className="studio-muted">{deepDive.methodology?.quota_warning}</p>
        <strong>Weighted exploratory opportunity assessment</strong>
        <p className="studio-muted">Score: {fmt(deepDive.opportunity_assessment?.exploratory_score)} / 100 · {deepDive.opportunity_assessment?.component_count ?? 0}/5 dimensions · {deepDive.opportunity_assessment?.available_weight_percent ?? 0}% weight covered · {deepDive.opportunity_assessment?.status ?? "not assessed"}. Missing: {(deepDive.opportunity_assessment?.missing_components || []).join(", ") || "none"}.</p>
        <div className="competitor-summary-grid">{Object.entries(deepDive.opportunity_assessment?.components || {}).map(([key, value]: [string, any]) => <article className="studio-editorial-card" key={key}><small>{key.replaceAll("_", " ")}</small><h3>{fmt(value.score)} / 100</h3><small>Weight {value.weight_percent}%</small><p>{value.basis}</p></article>)}</div>
        <p className="studio-muted">{deepDive.opportunity_assessment?.interpretation || "Exploratory proxy only."} {deepDive.opportunity_assessment?.scoring_rule || ""}</p>
        <strong>Commercial-language evidence (not revenue)</strong>
        <p className="studio-muted">{deepDive.commercial_signals?.videos_with_description ?? 0}/{deepDive.commercial_signals?.sample_size ?? 0} sampled descriptions available · sponsorship markers {deepDive.commercial_signals?.disclosure_marker_video_counts?.sponsorship ?? 0} · affiliate markers {deepDive.commercial_signals?.disclosure_marker_video_counts?.affiliate ?? 0} · product/service terms {deepDive.commercial_signals?.commercial_language_video_counts?.product_or_service ?? 0} · purchase-action terms {deepDive.commercial_signals?.commercial_language_video_counts?.purchase_action ?? 0}. {deepDive.commercial_signals?.warning || ""}</p>
        <strong>Production repeatability signals</strong>
        <p className="studio-muted">{deepDive.production_feasibility?.videos_published_last_90_days ?? 0} sampled videos published in the last 90 days · {deepDive.production_feasibility?.videos_published_last_180_days ?? 0} in 180 days · {deepDive.production_feasibility?.active_publication_months_last_180_days ?? 0}/6 active months · {deepDive.production_feasibility?.distinct_channels ?? 0} distinct channels · top three channel sample share {deepDive.production_feasibility?.top_three_channel_sample_share_percent ?? "n/a"}%. {deepDive.production_feasibility?.interpretation || ""}</p>
        <strong>Shorts / long-form length comparison</strong>
        <p className="studio-muted">{deepDive.format_sample_summary?.videos_with_duration ?? 0} videos have readable duration; {deepDive.format_sample_summary?.duration_unknown ?? 0} have unknown duration.</p>
        <div className="competitor-summary-grid">
          {Object.entries(deepDive.format_sample_summary?.duration_buckets || {}).map(([key, value]: [string, any]) => <div className="studio-editorial-card" key={key}><span>{key === "short_under_60s" ? "Under 60 seconds" : key === "short_61_to_180s" ? "61 to 180 seconds" : "Over 180 seconds"}</span><strong>{value.video_count} videos</strong><small>{value.share_percent == null ? "No duration sample" : value.share_percent + "% of duration-known sample"} · median {value.median_views_per_day == null ? "n/a" : fmt(value.median_views_per_day) + " views/day"}</small></div>)}
        </div>
        <p className="studio-muted">{deepDive.format_sample_summary?.warning || "Duration is a rough length proxy only."}</p>
        <strong>Sample distribution</strong>
        <p className="studio-muted">Median {fmt(deepDive.format_sample_summary?.all_sample?.median_views_per_day)} views/day · P75 {fmt(deepDive.format_sample_summary?.all_sample?.p75_views_per_day)} · P90 {fmt(deepDive.format_sample_summary?.all_sample?.p90_views_per_day)} · {deepDive.format_sample_summary?.all_sample?.distinct_channels ?? 0} distinct channels.</p>
        <strong>Competitor comparison and observed content opportunities</strong>
        <div className="competitor-summary-grid">
          {(deepDive.competitor_analysis?.competitors || []).slice(0, 8).map((competitor: any) => <div className="studio-editorial-card" key={competitor.channel_id}><span>{competitor.channel_title}</span><strong>{competitor.sampled_video_count} sampled videos</strong><small>{competitor.median_views_per_day == null ? "n/a" : fmt(competitor.median_views_per_day) + " median views/day"}</small></div>)}
        </div>
        <p className="studio-muted">Compared {deepDive.competitor_analysis?.competitor_channel_count ?? 0} channels. Sample median: {fmt(deepDive.competitor_analysis?.sample_median_views_per_day)} views/day.</p>
        {(deepDive.competitor_analysis?.observed_content_opportunities || []).length ? <div className="competitor-keywords">{deepDive.competitor_analysis.observed_content_opportunities.map((lead: any) => <span key={lead.term}>{lead.term}<b>{lead.sampled_videos} videos · {lead.observed_channels} channels · {fmt(lead.median_views_per_day)} median views/day</b><small> Above sample median, with limited channel coverage.</small></span>)}</div> : <p className="studio-muted">No content opportunity met the conservative sample thresholds in this scan.</p>}
        <p className="studio-muted">{deepDive.competitor_analysis?.warning || "Observed sample only; not proof of an unmet market need."}</p>
        <strong>Potential sub-niche signals</strong>
        <p className="studio-muted">Recurring title terms and two-word phrases, ranked by sample coverage. Select a lead to test it with five fresh query formulations; these remain exploratory samples, not validated niches or search-volume estimates.</p>
        <div className="competitor-keywords">{(deepDive.topic_clusters || []).slice(0, 15).map((cluster: any) => <span key={cluster.term}>{cluster.term} <b>{cluster.pattern_type === "phrase" ? "phrase" : "term"} · {cluster.video_count} videos · {cluster.distinct_channels} channels</b><small> · {cluster.median_views_per_day == null ? "n/a" : fmt(cluster.median_views_per_day) + " views/day median"}</small><button className="studio-voice" disabled={subNicheBusy !== null || deepBusy !== null} onClick={() => void runSubNiche(deepDive.niche_id, cluster.term)}>{subNicheBusy === cluster.term ? "Testing..." : "Test this sub-niche"}</button></span>)}</div>
        <strong>Frequent sampled title terms</strong>
        <p>{(deepDive.topic_signals || []).slice(0, 20).map((term: any) => term.term + " (" + term.occurrences + ")").join(" · ") || "No recurring terms found."}</p>
        <div className="competitor-video-list">{(deepDive.videos || []).slice(0, 15).map((video: any) => <div className="competitor-video-main" key={video.video_id}><a href={video.url} target="_blank" rel="noreferrer">{video.title}</a><span>{video.channel_title} · {fmt(video.views)} views · {fmt(video.views_per_day)} views/day · matched {video.matched_queries?.length || 0} queries</span></div>)}</div>
        <p className="studio-muted">{deepDive.methodology?.status}. Query overlap and title frequency are exploratory signals, not measured keyword volume.</p>
      </div>}
      {subNiche && <div className="studio-editorial-card">
        <strong>Sub-niche validation test: {subNiche.sub_niche_phrase}</strong>
        <p className="studio-muted">{subNiche.unique_video_count} unique videos across {subNiche.query_count} query variants · {subNiche.evidence?.confidence} evidence confidence · {fmt(subNiche.evidence?.provisional_score)} provisional signal / 100.</p>
        <p className="studio-muted">{subNiche.methodology?.quota_warning}</p>
        <strong>Weighted exploratory opportunity assessment</strong>
        <p className="studio-muted">Score: {fmt(subNiche.opportunity_assessment?.exploratory_score)} / 100 · {subNiche.opportunity_assessment?.component_count ?? 0}/5 dimensions · {subNiche.opportunity_assessment?.available_weight_percent ?? 0}% weight covered. {(subNiche.opportunity_assessment?.missing_components || []).join(", ")}</p>
        <div className="competitor-summary-grid">{Object.entries(subNiche.opportunity_assessment?.components || {}).map(([key, value]: [string, any]) => <article className="studio-editorial-card" key={key}><small>{key.replaceAll("_", " ")}</small><h3>{fmt(value.score)} / 100</h3><small>Weight {value.weight_percent}%</small></article>)}</div>
        <p className="studio-muted">{subNiche.opportunity_assessment?.interpretation || "Exploratory proxy only."}</p>
        <p className="studio-muted">Commercial language: sponsorship markers {subNiche.commercial_signals?.disclosure_marker_video_counts?.sponsorship ?? 0} · affiliate markers {subNiche.commercial_signals?.disclosure_marker_video_counts?.affiliate ?? 0} · product/service terms {subNiche.commercial_signals?.commercial_language_video_counts?.product_or_service ?? 0}. {subNiche.commercial_signals?.warning || ""}</p>
        <p className="studio-muted">Production supply sample: {subNiche.production_feasibility?.videos_published_last_90_days ?? 0} sampled videos in last 90 days · {subNiche.production_feasibility?.active_publication_months_last_180_days ?? 0}/6 active months · {subNiche.production_feasibility?.distinct_channels ?? 0} channels. {subNiche.production_feasibility?.interpretation || ""}</p>
        <p className="studio-muted">This is still a view-ranked, query-dependent sample—not keyword volume, total audience size, or proof of monetization.</p>
        <div className="competitor-summary-grid"><article className="studio-editorial-card"><small>Distinct channels</small><h3>{subNiche.evidence?.sample_quality?.distinct_channels ?? 0}</h3></article><article className="studio-editorial-card"><small>Median views/day</small><h3>{fmt(subNiche.evidence?.components?.median_public_views_per_day)}</h3></article><article className="studio-editorial-card"><small>Unique sample</small><h3>{subNiche.unique_video_count}</h3></article></div>
        <div className="competitor-video-list">{(subNiche.videos || []).slice(0, 12).map((video: any) => <div className="competitor-video-main" key={video.video_id}><a href={video.url} target="_blank" rel="noreferrer">{video.title}</a><span>{video.channel_title} · {fmt(video.views)} views · {fmt(video.views_per_day)} views/day · {video.matched_queries?.length || 0}/5 query variants</span></div>)}</div>
      </div>}
        <div className="studio-editorial-card"><strong>What this scan cannot decide yet</strong><ul>{scan.next_research_needed.map((item) => <li key={item}>{item}</li>)}</ul><p className="studio-muted">{scan.methodology.quota_warning} {scan.methodology.status}.</p></div>
      </>}
    </>}
  </section>;
}

function CompetitorResearch({ apiConnected, onNotice }: { apiConnected: boolean; onNotice: (message: string) => void }) {
  const [queryText, setQueryText] = useState("AI tools practical workflows\npersonal finance beginner guide\nhistory documentary explainers");
  const [result, setResult] = useState<CompetitorResult | null>(null);
  const [history, setHistory] = useState<Array<{ id: string; queries: string[]; created_at: string; result: CompetitorResult }>>([]);
  const [busy, setBusy] = useState(false);

  const loadHistory = async () => {
    if (!apiConnected) return;
    try {
      const response = await fetch("http://127.0.0.1:8765/api/research/competitors?limit=10");
      if (!response.ok) throw new Error("Could not load saved research");
      const data = await response.json() as { items: typeof history };
      setHistory(data.items);
      if (!result && data.items.length) setResult({ ...data.items[0].result, id: data.items[0].id, queries: data.items[0].queries, created_at: data.items[0].created_at });
    } catch { onNotice("Could not load competitor research history."); }
  };
  useEffect(() => { void loadHistory(); }, [apiConnected]);

  const runResearch = async () => {
    const queries = queryText.split(/[\n,]/).map((value) => value.trim()).filter(Boolean);
    if (!queries.length || queries.length > 3) { onNotice("Enter between one and three search phrases, one per line."); return; }
    setBusy(true);
    try {
      const response = await fetch("http://127.0.0.1:8765/api/research/competitors", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ queries, max_results: 20 }),
      });
      const data = await response.json() as CompetitorResult & { detail?: string };
      if (!response.ok) throw new Error(data.detail || "Research failed");
      setResult(data);
      await loadHistory();
      onNotice("Competitor research completed and saved locally.");
    } catch (error) { onNotice(error instanceof Error ? error.message : "Competitor research failed."); }
    finally { setBusy(false); }
  };

  const formatDuration = (seconds: number) => seconds >= 3600 ? Math.floor(seconds / 3600) + "h " + Math.floor(seconds % 3600 / 60) + "m" : Math.floor(seconds / 60) + "m " + seconds % 60 + "s";
  const formatDate = (value: string) => value ? new Date(value).toLocaleDateString() : "Date unavailable";

  return <section className="studio-panel competitor-workspace">
    <div className="studio-panel-heading"><div><h2>Competitor research</h2><p>Investigate public videos in a selected niche and compare visible performance.</p></div><span className="system-badge"><span /> {apiConnected ? "LOCAL API READY" : "API OFFLINE"}</span></div>
    {!apiConnected ? <p className="studio-muted">Start the local API and connect YouTube in Settings before running research.</p> : <>
      <p className="studio-muted">Search up to three phrases. Results use public YouTube Data API metadata; this does not expose competitors' private retention, CTR, revenue, or watch time.</p>
      <label className="competitor-label" htmlFor="competitor-queries">Search phrases (one per line)</label>
      <textarea id="competitor-queries" className="competitor-query" value={queryText} onChange={(event) => setQueryText(event.target.value)} rows={3} />
      <div className="studio-actions"><button className="studio-generate" disabled={busy} onClick={() => void runResearch()}><Search size={15} /> {busy ? "Researching..." : "Research competitors"}</button><button className="studio-voice" disabled={busy} onClick={() => void loadHistory()}>Refresh history</button></div>
      {history.length > 0 && <div className="competitor-history"><strong>Saved research</strong>{history.slice(0, 5).map((item) => <button key={item.id} onClick={() => setResult({ ...item.result, id: item.id, queries: item.queries, created_at: item.created_at })}>{item.queries.join(" · ")} <span>{formatDate(item.created_at)}</span></button>)}</div>}
      {result && <>
        <div className="competitor-summary-grid">
          <article className="studio-editorial-card"><small>Videos found</small><h3>{result.summary.video_count}</h3></article>
          <article className="studio-editorial-card"><small>Channels found</small><h3>{result.summary.channel_count}</h3></article>
          <article className="studio-editorial-card"><small>Median views</small><h3>{result.summary.median_views.toLocaleString()}</h3></article>
        </div>
        <div className="competitor-keywords"><strong>Common title terms</strong>{result.summary.top_keywords.map((item) => <span key={item.word}>{item.word} <b>{item.count}</b></span>)}</div>
        <div className="competitor-results-heading"><h3>Top public videos</h3><span>{result.queries.join(" · ")}</span></div>
        <div className="competitor-video-list">{result.videos.slice(0, 20).map((video) => <article className="competitor-video" key={video.video_id}>
          <div className="competitor-video-main"><a href={video.url} target="_blank" rel="noreferrer">{video.title}</a><span>{video.channel_title} · {formatDate(video.published_at)}</span><small>{video.matched_queries.join(" / ")}</small></div>
          <div className="competitor-video-stats"><strong>{video.views.toLocaleString()}</strong><span>views</span><strong>{video.views_per_day === null ? "—" : video.views_per_day.toLocaleString()}</strong><span>views/day</span><span>{formatDuration(video.duration_seconds)}</span></div>
        </article>)}</div>
        <p className="studio-muted competitor-footnote">{result.summary.note} Results are sorted by public view count, not by quality or audience retention.</p>
      </>}
    </>}
  </section>;
}

function YouTubeSettings({ apiConnected, onNotice }: { apiConnected: boolean; onNotice: (message: string) => void }) {
  const [channel, setChannel] = useState<{ id: string; title: string; views: number; subscribers: number | null; videos: number } | null>(null);
  const [connected, setConnected] = useState(false);
  const [analytics, setAnalytics] = useState<{ views: number; watch_time_hours: number; subscribers_gained: number; start_date: string; end_date: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const refresh = async () => {
    if (!apiConnected) return;
    try {
      const response = await fetch("http://127.0.0.1:8765/api/youtube/status");
      const data = await response.json() as { connected: boolean; channel: typeof channel };
      if (!response.ok) throw new Error("YouTube status unavailable");
      setConnected(data.connected); setChannel(data.channel);
    } catch { onNotice("Could not read YouTube connection status."); }
  };
  useEffect(() => { void refresh(); }, [apiConnected]);

  const connect = async () => {
    setBusy(true);
    try {
      const response = await fetch("http://127.0.0.1:8765/api/youtube/connect", { method: "POST" });
      const data = await response.json() as { authorization_url?: string; detail?: string };
      if (!response.ok || !data.authorization_url) throw new Error(data.detail || "Could not start Google authorization");
      window.open(data.authorization_url, "_blank", "noopener,noreferrer");
      onNotice("Google authorization opened. Approve read-only access, then return here and refresh status.");
    } catch (error) { onNotice(error instanceof Error ? error.message : "Could not connect YouTube."); }
    finally { setBusy(false); }
  };
  const loadAnalytics = async () => {
    setBusy(true);
    try {
      const response = await fetch("http://127.0.0.1:8765/api/youtube/analytics?days=28");
      const data = await response.json() as typeof analytics & { detail?: string };
      if (!response.ok) throw new Error(data.detail || "Analytics unavailable");
      setAnalytics(data);
    } catch (error) { onNotice(error instanceof Error ? error.message : "Could not load analytics."); }
    finally { setBusy(false); }
  };
  const disconnect = async () => {
    if (!window.confirm("Remove the saved YouTube authorization from this computer?")) return;
    setBusy(true);
    try {
      const response = await fetch("http://127.0.0.1:8765/api/youtube/connection", { method: "DELETE" });
      if (!response.ok) throw new Error("Disconnect failed");
      setConnected(false); setChannel(null); setAnalytics(null);
      onNotice("YouTube authorization removed from this computer.");
    } catch { onNotice("Could not remove the saved YouTube authorization."); }
    finally { setBusy(false); }
  };

  return <section className="studio-panel">
    <div className="studio-panel-heading"><div><h2>YouTube account</h2><p>Connect your channel to read channel details and analytics.</p></div><span className="system-badge"><span /> {connected ? "CONNECTED" : "NOT CONNECTED"}</span></div>
    {!apiConnected ? <p className="studio-muted">Start the local API before connecting your channel.</p> : <>
      <p className="studio-muted">This version requests read-only access only. It cannot upload, edit, or publish videos.</p>
      {channel && <div className="studio-editorial-card"><h3>{channel.title}</h3><p>Channel ID: {channel.id}</p><p>Lifetime public totals: {channel.views.toLocaleString()} views · {channel.subscribers === null ? "Subscriber count hidden" : channel.subscribers.toLocaleString() + " subscribers"} · {channel.videos.toLocaleString()} videos</p></div>}
      <div className="studio-actions">
        {!connected && <button className="studio-generate" disabled={busy} onClick={() => void connect()}><Youtube size={15} /> Connect Google account</button>}
        <button className="studio-voice" disabled={busy} onClick={() => void refresh()}>Refresh status</button>
        {connected && <button className="studio-voice" disabled={busy} onClick={() => void loadAnalytics()}>Load last 28 days</button>}
        {connected && <button className="studio-voice" disabled={busy} onClick={() => void disconnect()}>Disconnect</button>}
      </div>
      {analytics && <div className="studio-editorial-grid"><article className="studio-editorial-card"><strong>Last 28 days · {analytics.start_date} to {analytics.end_date}</strong><h3>{analytics.views.toLocaleString()} views</h3><p>{analytics.watch_time_hours.toLocaleString()} estimated watch hours · {analytics.subscribers_gained.toLocaleString()} subscribers gained</p></article></div>}
      <small className="studio-muted">Setup: Google Cloud project → enable YouTube Data API v3 and YouTube Analytics API → create Desktop app OAuth credentials → add the client ID and secret to the private .env file → restart the app. Tokens are stored in the operating-system keyring.</small>
    </>}
  </section>;
}


type LearningVideo = { video_id: string; title: string; url: string; views: number; watch_time_hours: number; average_view_duration_seconds: number; average_view_percentage: number; likes: number; comments: number; shares: number; subscribers_gained: number };
type LearningReport = { start_date: string; end_date: string; summary: { video_count: number; total_views: number; median_views: number; total_watch_time_hours: number; subscribers_gained: number; median_average_view_percentage: number | null }; videos: LearningVideo[]; insights: Array<{ kind: string; title: string; detail: string; confidence: string }>; limitations: string[]; history: Array<{ id: string; start_date: string; end_date: string; created_at: string }> };

function AnalyticsLearning({ apiConnected, onNotice }: { apiConnected: boolean; onNotice: (message: string) => void }) {
  const [days, setDays] = useState(28);
  const [report, setReport] = useState<LearningReport | null>(null);
  const [busy, setBusy] = useState(false);
  const load = async () => {
    if (!apiConnected) { onNotice("Start the local API before loading channel analytics."); return; }
    setBusy(true);
    try {
      const response = await fetch(`http://127.0.0.1:8765/api/youtube/learning?days=${days}`);
      const data = await response.json() as LearningReport & { detail?: string };
      if (!response.ok) throw new Error(data.detail || "Could not load performance analysis.");
      setReport(data);
    } catch (error) {
      onNotice(error instanceof Error ? error.message : "Could not load performance analysis.");
    } finally { setBusy(false); }
  };
  return <section className="studio-panel">
    <div className="studio-panel-heading"><div><h2>Analytics & Learning</h2><p>Measure your own videos and turn repeatable signals into cautious production suggestions.</p></div><span className="system-badge"><span /> {report ? "REPORT LOADED" : "WAITING FOR DATA"}</span></div>
    <div className="studio-actions">
      <select className="studio-select" value={days} onChange={(event) => setDays(Number(event.target.value))} aria-label="Analytics period">
        <option value={7}>Last 7 days</option><option value={28}>Last 28 days</option><option value={90}>Last 90 days</option>
      </select>
      <button className="studio-generate" disabled={!apiConnected || busy} onClick={() => void load()}>{busy ? "Analyzing…" : "Analyze channel performance"}</button>
    </div>
    {!report ? <p className="studio-muted">Connect your YouTube account in Settings, then run an analysis. The first run creates a local history snapshot.</p> : <>
      <p className="studio-muted">Reporting period: {report.start_date} to {report.end_date}. The newest two days are excluded to allow for reporting delays.</p>
      <div className="studio-editorial-grid">
        <article className="studio-editorial-card"><strong>Views</strong><h3>{report.summary.total_views.toLocaleString()}</h3><p>Across {report.summary.video_count} videos returned by Analytics</p></article>
        <article className="studio-editorial-card"><strong>Watch time</strong><h3>{report.summary.total_watch_time_hours.toLocaleString()} h</h3><p>Estimated watch hours in this period</p></article>
        <article className="studio-editorial-card"><strong>Subscribers gained</strong><h3>{report.summary.subscribers_gained.toLocaleString()}</h3><p>Attributed to these videos in the report</p></article>
        <article className="studio-editorial-card"><strong>Median viewed</strong><h3>{report.summary.median_average_view_percentage === null ? "—" : report.summary.median_average_view_percentage + "%"}</h3><p>Median average view percentage</p></article>
      </div>
      <div className="studio-section-heading"><div><h3>Learning signals</h3><p>Relative to your own channel in this period, not universal YouTube benchmarks.</p></div></div>
      <div className="studio-editorial-grid">{report.insights.map((item) => <article className="studio-editorial-card" key={item.kind}><div className="studio-card-meta">{item.confidence.toUpperCase()} CONFIDENCE</div><h3>{item.title}</h3><p>{item.detail}</p></article>)}</div>
      <div className="studio-section-heading"><div><h3>Video performance</h3><p>Sorted by views during the selected period.</p></div></div>
      <div className="competitor-results">{report.videos.slice(0, 20).map((video) => <article className="competitor-result" key={video.video_id}>
        <div className="competitor-result-main"><strong><a href={video.url} target="_blank" rel="noreferrer">{video.title}</a></strong><span>{video.video_id}</span></div>
        <div className="competitor-result-stats"><strong>{video.views.toLocaleString()}</strong><span>views</span><strong>{video.average_view_percentage ? video.average_view_percentage + "%" : "—"}</strong><span>avg viewed</span><strong>{video.average_view_duration_seconds ? Math.round(video.average_view_duration_seconds) + "s" : "—"}</strong><span>avg view</span></div>
      </article>)}</div>
      <div className="studio-section-heading"><div><h3>Saved analysis history</h3><p>Recent reports stored locally (metadata only).</p></div></div>
      <div className="studio-muted">{report.history.length ? report.history.map((item) => <p key={item.id}>{item.start_date} → {item.end_date} · saved {item.created_at}</p>) : "No saved reports yet."}</div>
      <div className="studio-editorial-card"><strong>Interpretation limits</strong>{report.limitations.map((item) => <p key={item}>{item}</p>)}</div>
    </>}
  </section>;
}


type PublishingDraft = { id: string; project_id: string; content_type: "short" | "long"; batch_number: number | null; title: string; description: string; status: string; created_at: string };
function PublishingQueue({ apiConnected, onNotice }: { apiConnected: boolean; onNotice: (message: string) => void }) {
  const [projects, setProjects] = useState<StudioProject[]>([]);
  const [projectId, setProjectId] = useState("");
  const [batch, setBatch] = useState(1);
  const [title, setTitle] = useState("Auto Survival — Batch 1");
  const [description, setDescription] = useState("");
  const [drafts, setDrafts] = useState<PublishingDraft[]>([]);
  const [busy, setBusy] = useState(false);
  const [previewUrl, setPreviewUrl] = useState("");
  const base = "http://127.0.0.1:8765";

  const load = async () => {
    const [projectResponse, draftResponse] = await Promise.all([
      fetch(base + "/api/projects"), fetch(base + "/api/publishing/drafts")
    ]);
    if (!projectResponse.ok || !draftResponse.ok) throw new Error("Could not load publishing data");
    const projectData = await projectResponse.json() as { items: StudioProject[] };
    const draftData = await draftResponse.json() as { items: PublishingDraft[] };
    setProjects(projectData.items); setDrafts(draftData.items);
    if (!projectId && projectData.items.length) setProjectId(projectData.items[0].id);
  };

  useEffect(() => {
    if (!apiConnected) return;
    void load().catch(() => onNotice("Could not load the publishing queue."));
  }, [apiConnected]);

  const createDraft = async (contentType: "short" | "long") => {
    if (!projectId || !title.trim()) { onNotice("Choose a project and enter a title first."); return; }
    setBusy(true);
    try {
      const response = await fetch(base + "/api/publishing/drafts", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ project_id: projectId, content_type: contentType, batch_number: contentType === "short" ? batch : null, title, description })
      });
      const data = await response.json() as { draft?: PublishingDraft; detail?: string };
      if (!response.ok || !data.draft) throw new Error(data.detail || "Could not create the draft");
      setDrafts((items) => [data.draft!, ...items]);
      onNotice("Draft added to review. Nothing has been uploaded to YouTube.");
    } catch (error) { onNotice(error instanceof Error ? error.message : "Draft creation failed."); }
    finally { setBusy(false); }
  };

  const review = async (draft: PublishingDraft, status: "approved_for_manual_upload" | "rejected") => {
    setBusy(true);
    try {
      const response = await fetch(base + "/api/publishing/drafts/" + draft.id + "/status", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ status })
      });
      const data = await response.json() as { draft?: PublishingDraft; detail?: string };
      if (!response.ok || !data.draft) throw new Error(data.detail || "Could not update draft");
      setDrafts((items) => items.map((item) => item.id === draft.id ? data.draft! : item));
      onNotice(status === "approved_for_manual_upload" ? "Approved for manual upload. The app did not publish it." : "Draft rejected.");
    } catch (error) { onNotice(error instanceof Error ? error.message : "Review action failed."); }
    finally { setBusy(false); }
  };

  return <section className="section-block publishing-workspace">
    <div className="section-heading"><div><h2>Publishing queue</h2><p>Prepare, inspect and approve finished videos before you upload them yourself.</p></div><span className="system-badge"><span /> MANUAL UPLOAD ONLY</span></div>
    {!apiConnected ? <div className="empty-inline">Start the local API to manage publishing drafts.</div> : <>
      <div className="panel publishing-create">
        <div className="panel-heading"><div><h2>Create a review draft</h2><p>Only already-rendered final MP4 files can enter this queue.</p></div></div>
        <div className="publishing-fields">
          <label>Project<select value={projectId} onChange={(event) => setProjectId(event.target.value)}><option value="">Choose project</option>{projects.map((project) => <option key={project.id} value={project.id}>{project.title}</option>)}</select></label>
          <label>Short batch<select value={batch} onChange={(event) => setBatch(Number(event.target.value))}>{Array.from({ length: 10 }, (_, index) => <option key={index + 1} value={index + 1}>Batch {index + 1}</option>)}</select></label>
          <label className="publishing-wide">YouTube title<input value={title} maxLength={100} onChange={(event) => setTitle(event.target.value)} /></label>
          <label className="publishing-wide">Description<textarea value={description} maxLength={5000} rows={4} onChange={(event) => setDescription(event.target.value)} placeholder="Description, context and links..." /></label>
        </div>
        <div className="publishing-actions"><button className="primary-button" disabled={busy || !projectId} onClick={() => void createDraft("short")}>Add batch Short</button><button className="secondary-button" disabled={busy || !projectId} onClick={() => void createDraft("long")}>Add 8–10 min film</button></div>
        <p className="publishing-warning"><ShieldCheck size={15} /> Approval here is not a YouTube upload. No upload permission is requested or used.</p>
      </div>
      <div className="publishing-list">
        <div className="panel-heading"><div><h2>Review queue</h2><p>{drafts.length} saved draft{drafts.length === 1 ? "" : "s"}</p></div><button className="text-link" onClick={() => void load().catch(() => onNotice("Could not refresh drafts."))}>Refresh</button></div>
        {drafts.length === 0 ? <div className="empty-inline"><UploadCloud size={18} /><span>No publishing drafts yet. Assemble a final video first, then add it above.</span></div> : drafts.map((draft) => <article className="publishing-draft" key={draft.id}>
          <div className="publishing-draft-main"><div><strong>{draft.title}</strong><span>{draft.content_type === "short" ? "Batch " + draft.batch_number + " Short" : "Long-form film"} · {draft.created_at}</span></div><span className={"publishing-status " + draft.status}>{draft.status.replace(/_/g, " ")}</span></div>
          <p>{draft.description || "No description provided."}</p>
          <div className="publishing-actions"><button className="secondary-button" onClick={() => setPreviewUrl(base + "/api/publishing/drafts/" + draft.id + "/video")}>Preview video</button>{draft.status === "pending_review" && <><button className="primary-button" disabled={busy} onClick={() => void review(draft, "approved_for_manual_upload")}>Approve for manual upload</button><button className="secondary-button" disabled={busy} onClick={() => void review(draft, "rejected")}>Reject</button></>}</div>
        </article>)}
      </div>
      {previewUrl && <div className="panel publishing-preview"><div className="panel-heading"><div><h2>Video preview</h2><p>Local file preview only.</p></div><button className="text-link" onClick={() => setPreviewUrl("")}>Close</button></div><video controls preload="metadata" src={previewUrl} /></div>}
    </>}
  </section>;
}

type CalendarDraft = PublishingDraft & { scheduled_at: string | null; schedule_timezone: string | null };
function ContentCalendar({ apiConnected, onNotice }: { apiConnected: boolean; onNotice: (message: string) => void }) {
  const [drafts, setDrafts] = useState<CalendarDraft[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [scheduledLocal, setScheduledLocal] = useState("");
  const [busy, setBusy] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const base = "http://127.0.0.1:8765";
  const load = async () => {
    const response = await fetch(base + "/api/publishing/drafts?limit=200");
    if (!response.ok) throw new Error("Could not load calendar drafts");
    const data = await response.json() as { items: CalendarDraft[] };
    setDrafts(data.items);
    if (selectedId && !data.items.some((item) => item.id === selectedId)) setSelectedId("");
  };
  useEffect(() => { if (apiConnected) void load().catch(() => onNotice("Could not load the content calendar.")); }, [apiConnected, refresh]);
  const schedule = async () => {
    if (!selectedId || !scheduledLocal) { onNotice("Choose a draft and a date/time."); return; }
    const date = new Date(scheduledLocal);
    if (Number.isNaN(date.getTime())) { onNotice("Choose a valid date and time."); return; }
    const offsetMinutes = -date.getTimezoneOffset();
    const sign = offsetMinutes >= 0 ? "+" : "-";
    const absolute = Math.abs(offsetMinutes);
    const offset = sign + String(Math.floor(absolute / 60)).padStart(2, "0") + ":" + String(absolute % 60).padStart(2, "0");
    const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
    setBusy(true);
    try {
      const response = await fetch(base + "/api/publishing/drafts/" + selectedId + "/schedule", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ scheduled_at: scheduledLocal + ":00" + offset, timezone }) });
      const data = await response.json() as { draft?: CalendarDraft; detail?: string };
      if (!response.ok || !data.draft) throw new Error(data.detail || "Could not save schedule");
      setDrafts((items) => items.map((item) => item.id === selectedId ? data.draft! : item));
      setScheduledLocal("");
      onNotice("Planning time saved. The app will not upload or publish the video.");
    } catch (error) { onNotice(error instanceof Error ? error.message : "Could not save schedule."); }
    finally { setBusy(false); }
  };
  const unschedule = async (draft: CalendarDraft) => {
    setBusy(true);
    try {
      const response = await fetch(base + "/api/publishing/drafts/" + draft.id + "/schedule", { method: "DELETE" });
      const data = await response.json() as { draft?: CalendarDraft; detail?: string };
      if (!response.ok || !data.draft) throw new Error(data.detail || "Could not remove schedule");
      setDrafts((items) => items.map((item) => item.id === draft.id ? data.draft! : item));
      onNotice("Planning time removed.");
    } catch (error) { onNotice(error instanceof Error ? error.message : "Could not remove schedule."); }
    finally { setBusy(false); }
  };
  const scheduled = drafts.filter((item) => item.scheduled_at && item.status !== "rejected").sort((a, b) => (a.scheduled_at || "").localeCompare(b.scheduled_at || ""));
  const selectable = drafts.filter((item) => item.status !== "rejected");
  return <section className="section-block content-calendar">
    <div className="section-heading"><div><h2>Content calendar</h2><p>Plan your release dates and keep the publishing queue organised.</p></div><span className="system-badge"><span /> PLANNING ONLY</span></div>
    {!apiConnected ? <div className="empty-inline">Start the local API to use the content calendar.</div> : <>
      <div className="panel calendar-editor">
        <div className="panel-heading"><div><h2>Plan a release</h2><p>Choose a draft to set or change its planned date and time.</p></div></div>
        <div className="calendar-editor-fields">
          <label>Video draft<select value={selectedId} onChange={(event) => setSelectedId(event.target.value)}><option value="">Choose a draft</option>{selectable.map((draft) => <option key={draft.id} value={draft.id}>{draft.title} · {draft.content_type === "short" ? "Short batch " + draft.batch_number : "Long film"} · {draft.scheduled_at ? "planned · " : ""}{draft.status.replace(/_/g, " ")}</option>)}</select></label>
          <label>Planned date and time<input type="datetime-local" value={scheduledLocal} onChange={(event) => setScheduledLocal(event.target.value)} /></label>
        </div>
        <div className="publishing-actions"><button className="primary-button" disabled={busy || !selectedId || !scheduledLocal} onClick={() => void schedule()}>Save planned release</button><button className="secondary-button" disabled={busy} onClick={() => setRefresh((value) => value + 1)}>Refresh calendar</button></div>
        <p className="publishing-warning"><ShieldCheck size={15} /> Times use your computer timezone. This is a reminder only, not a YouTube scheduled upload.</p>
      </div>
      <div className="calendar-agenda">
        <div className="panel-heading"><div><h2>Planned releases</h2><p>{scheduled.length} planned item{scheduled.length === 1 ? "" : "s"}</p></div></div>
        {scheduled.length === 0 ? <div className="empty-inline"><CalendarDays size={18} /><span>No release times planned yet. Add a draft above to start your calendar.</span></div> : scheduled.map((draft) => <article className="calendar-entry" key={draft.id}>
          <div className="calendar-date"><strong>{new Date(draft.scheduled_at!).toLocaleDateString(undefined, { day: "2-digit", month: "short" })}</strong><span>{new Date(draft.scheduled_at!).toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" })}</span></div>
          <div className="calendar-entry-copy"><strong>{draft.title}</strong><span>{draft.content_type === "short" ? "Batch " + draft.batch_number + " Short" : "Long-form film"} · {draft.status.replace(/_/g, " ")}</span><small>Timezone: {draft.schedule_timezone || "UTC"}</small></div>
          <button className="secondary-button" disabled={busy} onClick={() => void unschedule(draft)}>Remove time</button>
        </article>)}
      </div>
    </>}
  </section>;
}

type MediaAsset = { id: string; project_id: string; project_title: string; name: string; kind: "image" | "audio" | "video"; extension: string; size_bytes: number; modified_at: string; batch_number: number | null; day_number: number | null; file_url: string };
function MediaLibrary({ apiConnected, onNotice }: { apiConnected: boolean; onNotice: (message: string) => void }) {
  const [assets, setAssets] = useState<MediaAsset[]>([]);
  const [projects, setProjects] = useState<StudioProject[]>([]);
  const [kind, setKind] = useState("all");
  const [projectId, setProjectId] = useState("all");
  const [counts, setCounts] = useState({ image: 0, audio: 0, video: 0 });
  const [busy, setBusy] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const base = "http://127.0.0.1:8765";
  useEffect(() => {
    if (!apiConnected) return;
    let active = true;
    const load = async () => {
      setBusy(true);
      try {
        const query = new URLSearchParams({ kind, limit: "500" });
        if (projectId !== "all") query.set("project_id", projectId);
        const [mediaResponse, projectResponse] = await Promise.all([fetch(base + "/api/media?" + query.toString()), fetch(base + "/api/projects")]);
        if (!mediaResponse.ok || !projectResponse.ok) throw new Error("Could not load media library");
        const mediaData = await mediaResponse.json() as { items: MediaAsset[]; counts: { image: number; audio: number; video: number } };
        const projectData = await projectResponse.json() as { items: StudioProject[] };
        if (active) { setAssets(mediaData.items); setCounts(mediaData.counts); setProjects(projectData.items); }
      } catch (error) { if (active) onNotice(error instanceof Error ? error.message : "Could not load media library."); }
      finally { if (active) setBusy(false); }
    };
    void load();
    return () => { active = false; };
  }, [apiConnected, kind, projectId, refresh]);
  const formatSize = (bytes: number) => bytes < 1024 * 1024 ? (bytes / 1024).toFixed(0) + " KB" : (bytes / (1024 * 1024)).toFixed(1) + " MB";
  const formatDate = (value: string) => new Date(value).toLocaleDateString(undefined, { day: "2-digit", month: "short", year: "numeric" });
  return <section className="section-block media-library">
    <div className="section-heading"><div><h2>Media library</h2><p>Browse generated images, voiceovers and rendered videos across your projects.</p></div><button className="secondary-button" disabled={!apiConnected || busy} onClick={() => setRefresh((value) => value + 1)}>Refresh library</button></div>
    {!apiConnected ? <div className="empty-inline">Start the local API to browse your generated media.</div> : <>
      <div className="media-summary">
        <div><strong>{counts.image}</strong><span>Images</span></div><div><strong>{counts.audio}</strong><span>Audio files</span></div><div><strong>{counts.video}</strong><span>Videos</span></div>
      </div>
      <div className="media-filters">
        <label>Media type<select value={kind} onChange={(event) => setKind(event.target.value)}><option value="all">All media</option><option value="image">Images</option><option value="audio">Audio</option><option value="video">Videos</option></select></label>
        <label>Project<select value={projectId} onChange={(event) => setProjectId(event.target.value)}><option value="all">All projects</option>{projects.map((project) => <option key={project.id} value={project.id}>{project.title}</option>)}</select></label>
        <span className="media-result-count">{assets.length} file{assets.length === 1 ? "" : "s"} shown{busy ? " · refreshing" : ""}</span>
      </div>
      {assets.length === 0 ? <div className="empty-inline"><Film size={18} /><span>No media files found for this filter. Generate images, voiceovers or videos in Content Studio first.</span></div> : <div className="media-grid">
        {assets.map((asset) => <article className="media-card" key={asset.id}>
          <div className="media-preview">
            {asset.kind === "image" ? <img src={base + asset.file_url} alt={asset.name} loading="lazy" /> : asset.kind === "video" ? <video controls preload="metadata" src={base + asset.file_url} /> : <div className="media-audio"><span>♫</span><audio controls preload="none" src={base + asset.file_url} /></div>}
          </div>
          <div className="media-card-copy"><strong title={asset.name}>{asset.name}</strong><span>{asset.project_title}</span><small>{asset.kind.toUpperCase()} · {formatSize(asset.size_bytes)} · {formatDate(asset.modified_at)}</small>{(asset.batch_number || asset.day_number) && <small>{asset.batch_number ? "Batch " + asset.batch_number : ""}{asset.batch_number && asset.day_number ? " · " : ""}{asset.day_number ? "Day " + asset.day_number : ""}</small>}</div>
        </article>)}
      </div>}
    </>}
  </section>;
}

function App() {
  const [active, setActive] = useState("Overview");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [paused, setPaused] = useState(false);
  const [apiConnected, setApiConnected] = useState(false);
  const [workerState, setWorkerState] = useState<{ running: boolean; registered_handlers: string[]; last_error: string | null } | null>(null);
  const [notice, setNotice] = useState("");
  const groups = [...new Set(navItems.map((item) => item.group))];

  useEffect(() => {
    let active = true;
    const loadLocalState = async () => {
      try {
        const [healthResponse, automationResponse, workerResponse] = await Promise.all([
          fetch("http://127.0.0.1:8765/api/health"),
          fetch("http://127.0.0.1:8765/api/automation"),
          fetch("http://127.0.0.1:8765/api/worker"),
        ]);
        if (!healthResponse.ok || !automationResponse.ok || !workerResponse.ok) throw new Error("Local API unavailable");
        const automation = await automationResponse.json() as { paused: boolean };
        const worker = await workerResponse.json() as { running: boolean; registered_handlers: string[]; last_error: string | null };
        if (active) {
          setApiConnected(true);
          setPaused(automation.paused);
          setWorkerState(worker);
        }
      } catch {
        if (active) setApiConnected(false);
      }
    };
    void loadLocalState();
    return () => { active = false; };
  }, []);

  const toggleAutomation = async () => {
    try {
      const response = await fetch("http://127.0.0.1:8765/api/automation/pause", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ paused: !paused }),
      });
      if (!response.ok) throw new Error("Could not update automation state");
      const result = await response.json() as { paused: boolean };
      setPaused(result.paused);
      setNotice(result.paused ? "Automation paused and saved locally." : "Automation resumed. No production jobs are active yet.");
    } catch {
      setNotice("Local API is not running. Start the backend service before changing automation settings.");
    }
  };

  const selectNav = (label: string) => {
    setActive(label);
    setSidebarOpen(false);
    if (!["Overview", "Content Production", "Niche Intelligence", "Competitor Research", "Analytics & Learning", "Settings"].includes(label)) setNotice(label + " workspace is being built. The overview is the current preview.");
    else setNotice("");
  };

  return (
    <div className="app-shell">
      <aside className={`sidebar ${sidebarOpen ? "sidebar-open" : ""}`}>
        <div className="brand">
          <div className="brand-mark"><span>S</span><i /></div>
          <div><div className="brand-name">AUTO SURVIVAL</div><div className="brand-sub">ENGINE <span>•</span> LOCAL WORKSPACE</div></div>
        </div>
        <div className="workspace-switch">
          <div className="workspace-avatar">AS</div>
          <div className="workspace-copy"><strong>Auto Survival</strong><span>YouTube channel</span></div>
          <ChevronDown size={15} />
        </div>
        <nav className="nav">
          {groups.map((group) => (
            <div className="nav-group" key={group}>
              <div className="nav-label">{group}</div>
              {navItems.filter((item) => item.group === group).map((item) => {
                const Icon = item.icon;
                return <button key={item.label} className={`nav-item ${active === item.label ? "active" : ""}`} onClick={() => selectNav(item.label)}>
                  <Icon size={17} strokeWidth={1.8} /><span>{item.label}</span>
                  {item.label === "Publishing Queue" && <b className="nav-count">0</b>}
                </button>;
              })}
            </div>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="help-card"><div className="help-icon"><CircleHelp size={16} /></div><strong>Need a hand?</strong><p>Get help setting up your channel workspace.</p><button onClick={() => setNotice("Setup guide will be available in a later build.")}>Open setup guide <span>↗</span></button></div>
          <div className="profile"><div className="profile-avatar">A</div><div><strong>Workspace owner</strong><span>Local administrator</span></div><MoreHorizontal size={18} /></div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="top-left"><button className="mobile-menu" onClick={() => setSidebarOpen(!sidebarOpen)}><Menu size={20} /></button><div className="breadcrumb">Workspace <span>/</span> <strong>{active}</strong></div></div>
          <div className="top-actions"><div className="local-pill"><span className="pulse-dot" /> LOCAL MODE</div><button className="icon-button" aria-label="Search" onClick={() => setNotice("Search will be enabled as project data is added.")}><Search size={18} /></button><button className="icon-button notification" aria-label="Notifications" onClick={() => setNotice("You're all caught up. No notifications yet.")}><Bell size={18} /><i /></button><div className="top-avatar">A</div></div>
        </header>

        <div className="page-content">
          {notice && <div className="notice"><AlertCircle size={16} /><span>{notice}</span><button onClick={() => setNotice("")}>Dismiss</button></div>}
          {active === "Niche Intelligence" ? <NicheIntelligence apiConnected={apiConnected} onNotice={setNotice} /> : active === "Competitor Research" ? <CompetitorResearch apiConnected={apiConnected} onNotice={setNotice} /> : active === "Analytics & Learning" ? <AnalyticsLearning apiConnected={apiConnected} onNotice={setNotice} /> : active === "Settings" ? <YouTubeSettings apiConnected={apiConnected} onNotice={setNotice} /> : active === "Media Library" ? <MediaLibrary apiConnected={apiConnected} onNotice={setNotice} /> : active === "Publishing Queue" ? <PublishingQueue apiConnected={apiConnected} onNotice={setNotice} /> : active === "Content Calendar" ? <ContentCalendar apiConnected={apiConnected} onNotice={setNotice} /> : active === "Content Production" ? <ProductionWorkspace /> : <>
          <section className="welcome-row">
            <div><div className="eyebrow"><span className="eyebrow-line" /> YOUR CHANNEL COMMAND CENTER</div><h1>Good to see you<span className="accent">.</span></h1><p className="welcome-sub">Everything happening with Auto Survival, in one place.</p></div>
            <div className="welcome-actions"><button className={`secondary-button ${paused ? "paused" : ""}`} onClick={() => void toggleAutomation()}>{paused ? <Play size={15} /> : <Pause size={15} />}{paused ? "Resume automation" : "Pause automation"}</button><button className="primary-button" onClick={() => selectNav("Niche Intelligence")}><Plus size={17} /> Create content</button></div>
          </section>

          <section className="status-banner">
            <div className="status-symbol"><ShieldCheck size={19} /></div>
            <div className="status-copy"><strong>{paused ? "Automation is paused" : "Your workspace is ready for setup"}</strong><span>{paused ? "No new background tasks will be started in this preview." : "Connect your YouTube channel and configure the production pipeline to get started."}</span></div>
            <button onClick={() => selectNav("Settings")}>View setup <span>→</span></button>
          </section>

          <section className="section-block">
            <div className="section-heading"><div><h2>Channel performance</h2><p>Your channel metrics will appear here after connection.</p></div><button className="range-select" onClick={() => setNotice("Date range controls will be available after analytics integration.")}>Last 28 days <ChevronDown size={14} /></button></div>
            <div className="metric-grid">
              {metrics.map((metric) => { const Icon = metric.icon; return <article className="metric-card" key={metric.label}>
                <div className="metric-top"><span>{metric.label}</span><div className={`metric-icon ${metric.tone}`}><Icon size={17} /></div></div>
                <div className="metric-value">{metric.value}</div><div className="metric-foot"><span className="metric-neutral">{metric.change}</span></div>
              </article>; })}
            </div>
          </section>

          <div className="dashboard-grid">
            <section className="panel performance-panel">
              <div className="panel-heading"><div><h2>Views over time</h2><p>Analytics will populate after YouTube is connected.</p></div><button className="more-button" aria-label="More options"><MoreHorizontal size={19} /></button></div>
              <div className="chart-placeholder">
                <div className="chart-y-labels"><span>—</span><span>—</span><span>—</span><span>—</span></div>
                <div className="chart-main">
                  <div className="chart-gridlines"><i /><i /><i /><i /></div>
                  <svg viewBox="0 0 720 190" preserveAspectRatio="none" className="chart-svg" aria-label="Empty analytics chart">
                    <defs><linearGradient id="chartFill" x1="0" x2="0" y1="0" y2="1"><stop offset="0%" stopColor="#8b75ff" stopOpacity=".22" /><stop offset="100%" stopColor="#8b75ff" stopOpacity="0" /></linearGradient></defs>
                    <path d={chartValues.map((v, i) => `${i === 0 ? "M" : "L"} ${i * 31} ${175 - v * 1.35}`).join(" ") + " L 713 190 L 0 190 Z"} fill="url(#chartFill)" opacity=".35" />
                    <path d={chartValues.map((v, i) => `${i === 0 ? "M" : "L"} ${i * 31} ${175 - v * 1.35}`).join(" ")} fill="none" stroke="#8874ef" strokeWidth="2.5" strokeDasharray="5 7" opacity=".5" />
                  </svg>
                  <div className="chart-empty"><div className="chart-empty-icon"><Activity size={19} /></div><strong>Waiting for your data</strong><span>Connect YouTube to unlock channel insights.</span></div>
                  <div className="chart-x-labels"><span>28 days ago</span><span>14 days ago</span><span>Today</span></div>
                </div>
              </div>
              <div className="chart-legend"><span><i /> Views</span><small>Illustrative placeholder — not real channel data</small></div>
            </section>

            <section className="panel setup-panel">
              <div className="panel-heading"><div><h2>Getting started</h2><p>Your first steps to full automation.</p></div><span className="progress-count">0 / 3</span></div>
              <div className="setup-progress"><span /></div>
              <div className="setup-list">
                {tasks.map((task, i) => { const Icon = task.icon; return <button className="setup-item" key={task.title} onClick={() => setNotice(task.title + " — setup flow will be implemented next.")}>
                  <div className={`setup-icon ${task.color}`}><Icon size={17} /></div><div className="setup-text"><strong>{task.title}</strong><span>{task.detail}</span><small>{task.state}</small></div><span className="setup-arrow">↗</span>
                </button>; })}
              </div>
            </section>
          </div>

          <div className="dashboard-grid lower-grid">
            <section className="panel pipeline-panel">
              <div className="panel-heading"><div><h2>Content pipeline</h2><p>Track every piece from idea to published video.</p></div><button className="text-link" onClick={() => selectNav("Content Studio")}>Open studio <span>→</span></button></div>
              <div className="pipeline-stages">
                {[["Ideas","0",Lightbulb],["In production","0",WandSparkles],["Ready to publish","0",CheckCircle2],["Published","0",Radio]].map(([label, count, Icon]) => {
                  const StageIcon = Icon as typeof Lightbulb;
                  return <div className="pipeline-stage" key={label as string}><div className="stage-icon"><StageIcon size={17} /></div><strong>{count as string}</strong><span>{label as string}</span></div>;
                })}
              </div>
              <div className="empty-inline"><ListVideo size={17} /><span>Your content will show up here once you create a project.</span></div>
            </section>

            <section className="panel system-panel">
              <div className="panel-heading"><div><h2>System status</h2><p>Local services and integrations.</p></div><span className="system-badge"><span /> {apiConnected ? "API CONNECTED" : "API OFFLINE"}</span></div>
              <div className="system-list">{jobs.map((job) => <div className="system-row" key={job.name}><span className={`system-dot ${job.name === "Local API" ? (apiConnected ? "green" : "muted") : job.dot}`} /><div className="system-copy"><strong>{job.name}</strong><span>{job.detail}</span></div><small>{job.name === "Local API" ? (apiConnected ? "Connected" : "Not running") : job.name === "Production pipeline" ? (workerState?.running ? (workerState.registered_handlers.length ? "Worker ready" : "No handlers configured") : "Offline") : job.status}</small></div>)}</div>
              <div className="system-footer"><Gauge size={15} /><span>{!apiConnected ? "Start the local API to enable desktop controls." : workerState?.running ? (workerState.registered_handlers.length ? "Background worker is running with registered handlers." : "Background worker is online, but no production handlers are connected yet.") : "Local API is responding; background worker is offline."}</span></div>
            </section>
          </div>

          <footer className="footer"><div><span className="footer-mark">S</span> AUTO SURVIVAL ENGINE <span className="footer-divider">/</span> <span>LOCAL-FIRST CREATOR OS</span></div><div><span className="footer-status"><i /> UI PREVIEW</span><span>Version 0.1.0</span></div></footer>
          </>}
        </div>
      </main>
      {sidebarOpen && <button className="mobile-scrim" aria-label="Close navigation" onClick={() => setSidebarOpen(false)} />}
    </div>
  );
}

export default App;