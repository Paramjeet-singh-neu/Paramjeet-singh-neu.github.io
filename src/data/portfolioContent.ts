export type CareerEntry = {
  role: string;
  company: string;
  dates: string;
  yearLabel: string;
  location: string;
  employment: string;
  bullets: string[];
};

export type ProjectLink = {
  label: string;
  url: string;
};

export type Project = {
  title: string;
  date: string;
  badge?: string;
  featured?: boolean;
  description: string;
  details: string;
  tech: string[];
  links: ProjectLink[];
  image: string;
};

export type SkillCategory = {
  name: string;
  skills: string[];
  emphasis?: string[];
};

export type Award = {
  title: string;
  date?: string;
  subtitle?: string;
  detail: string;
  link?: string;
};

export type AwardGroup = {
  label: string;
  items: Award[];
};

export const experience: CareerEntry[] = [
  {
    role: "Instructional Assistant",
    company: "Northeastern University",
    dates: "Aug 2025 – Feb 2026",
    yearLabel: "2025–26",
    location: "Boston, MA",
    employment: "Part-time",
    bullets: [
      "Supported instruction for database design and SQL systems courses",
      "Reviewed student work on schema design, normalization, and query optimization",
      "Reinforced production-grade SQL patterns through one-on-one sessions",
    ],
  },
  {
    role: "AI Engineer — ML & AI Solutions",
    company: "Acuvate Software",
    dates: "Mar 2023 – Aug 2024",
    yearLabel: "2023–24",
    location: "Bengaluru, India",
    employment: "Full-time",
    bullets: [
      "Built production RAG system using GPT-4, Azure AI Search, and vector embeddings; improved scoring accuracy across multilingual inputs",
      "Designed automated scoring/evaluation frameworks for LLM classification pipelines, reducing error rates by 60% across diverse input types",
      "Shipped deep learning pipelines on Azure OpenAI with model drift monitoring and REST API integrations for low-latency inference",
      "Built hybrid scoring system (Azure OpenAI + OCR + Azure Functions) with human-in-the-loop validation, cutting manual review by 60%",
    ],
  },
  {
    role: "Software Engineer — Data Engineering",
    company: "Acuvate Software",
    dates: "Jun 2021 – Mar 2023",
    yearLabel: "2021–23",
    location: "Hyderabad, India",
    employment: "Full-time",
    bullets: [
      "Built Python data pipelines across 100+ sources, generating structured training datasets and evaluation benchmarks for production ML",
      "Engineered semantic scoring platform with embeddings and NLP techniques, reducing retrieval time by 35%",
      "Designed ETL pipelines with statistical validation and quality controls, improving processing reliability by 50%",
    ],
  },
];

export const projects: Project[] = [
  {
    title: "CiteDrift",
    date: "Sep 2026",
    featured: true,
    description:
      "Measures which sources Google's AI Overview cites for healthcare queries, and whether those citations stay put.",
    details:
      "Twelve queries on type 2 diabetes, hypertension, and pulmonary arterial hypertension, collected daily for Austin, TX. Across 12 runs and 1,082 citations, AI Overviews appeared on 141 of 144 attempts. Academic sources were 23.3% of clinician-phrased citations and none of the patient-phrased ones. YouTube was cited most often; professional medical societies never reached the top three.",
    tech: ["Python", "SerpApi", "GitHub Actions"],
    links: [
      {
        label: "Report",
        url: "https://paramjeet-singh-neu.github.io/citedrift.html",
      },
      {
        label: "GitHub",
        url: "https://github.com/Paramjeet-singh-neu/citedrift",
      },
    ],
    image: "",
  },
  {
    title: "CoachMe",
    date: "Apr 2026",
    badge: "🏆 Grand Prize — Voxel51 × TwelveLabs Hackathon",
    featured: true,
    description:
      "FiftyOne plugin that turns a video library into an AI sports coach.",
    details:
      "Eight operators index reference technique, score a new clip, and return timestamped coaching. CoachCheck cross-verifies claims, and TechniqueSync lines up movement phases against a pro. Similarity uses 512-d Marengo 3.0 embeddings, not a text-search proxy. Built with Aatmaj Rajore.",
    tech: ["Python", "FiftyOne", "TwelveLabs", "Computer Vision"],
    links: [
      { label: "GitHub", url: "https://github.com/Paramjeet-singh-neu/CoachMe" },
    ],
    image: "/images/projects/coachme.png",
  },
  {
    title: "ConNET",
    date: "Apr 2026",
    badge: "🏆 1st Place — Cursor Hack-a-Sprint 2026",
    featured: true,
    description:
      "Networking agent with its own inbox. It researches someone, writes the email, and remembers how the conversation went.",
    details:
      "Outbound drafts stay under 300 characters. Inbound mail is classified as recruiter, founder, networking, agent, or spam. A second agent can introduce the two humans. Follow-ups depend on reply sentiment and stop after three attempts. The dashboard is a D3 graph colored by warmth.",
    tech: ["Python", "LangChain", "GPT-4o", "Inkbox", "Flask", "React"],
    links: [
      { label: "GitHub", url: "https://github.com/Paramjeet-singh-neu/ConNET" },
    ],
    image: "/images/projects/connet.png",
  },
  {
    title: "Cornerman",
    date: "May 2026",
    badge: "Cursor Boston × Hult Sports Hack 2026",
    featured: true,
    description:
      "A boxing tutor that asks one question instead of handing over the correction.",
    details:
      "The athlete states the intent, records a clip, and predicts the flag before the model speaks. GPT-4o vision cites one timestamp and is not allowed to state the fix. A separate call checks whether the next round actually transferred. The app reads a prebaked manifest, so the demo makes no live API calls.",
    tech: ["Python", "GPT-4o", "OpenCV", "Streamlit"],
    links: [
      {
        label: "GitHub",
        url: "https://github.com/Paramjeet-singh-neu/Cornerman",
      },
    ],
    image: "",
  },
  {
    title: "FinSight",
    date: "May 2026",
    featured: true,
    description:
      "Distributed research assistant that answers questions over real SEC 10-K filings and cites the passage.",
    details:
      "Akka Typed actors ingest Apple, Microsoft, and JPMorgan filings from EDGAR, embed the chunks, and search ChromaDB. Session memory carries follow-up questions. Akka HTTP serves a terminal-style UI and a lab for supervision, behavior switching, and stream backpressure.",
    tech: ["Java", "Akka", "ChromaDB", "OpenAI", "SEC EDGAR"],
    links: [
      {
        label: "GitHub",
        url: "https://github.com/Paramjeet-singh-neu/FinSight",
      },
    ],
    image: "/images/finsight.png",
  },
  {
    title: "CertForge",
    date: "Jun 2026",
    badge: "Microsoft Agents League — Reasoning Agents",
    featured: true,
    description:
      "Eight agents that plan a certification path, then argue about whether the learner is actually ready.",
    details:
      "A critic challenges the assessment with historical evidence. The predictor runs pass, borderline, and fail scenarios and can loop weak areas up to three times. Statistics stay in code so the numbers are not a model's guess. Every learner in the demo is synthetic.",
    tech: ["Python", "Microsoft Foundry", "Multi-agent"],
    links: [
      {
        label: "GitHub",
        url: "https://github.com/Paramjeet-singh-neu/CertForge---Reasoning-Agents-Microsoft-Agents-League-",
      },
      { label: "Demo", url: "https://youtu.be/M6jq5Ae43qo" },
    ],
    image: "",
  },
  {
    title: "War Room",
    date: "Jun 2026",
    description:
      "Incident crew: logs, metrics, and deploys are investigated in parallel, then correlated into one root-cause call.",
    details:
      "Each specialist returns a structured finding and never sees the other sources. The commander ranks a hypothesis from timestamp overlap. A live mode can paste real logs and pull recent commits from the GitHub API.",
    tech: ["Python", "GPT-4o", "asyncio"],
    links: [
      { label: "GitHub", url: "https://github.com/Paramjeet-singh-neu/war-room" },
    ],
    image: "",
  },
  {
    title: "CoachMe+ Canvas",
    date: "May 2026",
    badge: "Generative UI Hackathon",
    description:
      "Coaching canvas where the score rings and drill timeline update from the same state the agent sees.",
    details:
      "A LangGraph tool analyzes a boxing clip with TwelveLabs and writes the result into shared agent state. CopilotKit renders that snapshot instead of parsing chat text. Built as a separate interface on the CoachMe idea.",
    tech: ["TypeScript", "LangGraph", "CopilotKit", "TwelveLabs", "Gemini"],
    links: [
      {
        label: "GitHub",
        url: "https://github.com/Paramjeet-singh-neu/Generative-UI-Global-Hackathon-Agentic-Interfaces",
      },
    ],
    image: "",
  },
  {
    title: "QuickQuiz",
    date: "2025 – Jun 2026",
    description:
      "Turns a lecture PDF into a quiz, then saves the run behind a login.",
    details:
      "A multi-agent pipeline still does the document read and question generation. FastAPI adds Ludwitt sign-in, credit-billed analysis, and stored quiz history. Offline mode skips the model.",
    tech: ["Python", "FastAPI", "React", "LangChain"],
    links: [
      { label: "Live", url: "https://quick-quiz-seven-coral.vercel.app" },
      {
        label: "GitHub",
        url: "https://github.com/Paramjeet-singh-neu/QuickQuiz",
      },
    ],
    image: "/images/quickquiz.png",
  },
  {
    title: "Helix",
    date: "May 2026",
    badge: "watsonx Orchestrate Hackathon",
    description:
      "IT helpdesk agent that searches a knowledge base before it opens a ticket.",
    details:
      "Ten common issues are scored for confidence. A ticket is created only when that score is low or the suggested fix fails. Priority is read from the way the request is worded, and the same user can ask for status later.",
    tech: ["Python", "watsonx Orchestrate"],
    links: [
      {
        label: "GitHub",
        url: "https://github.com/Paramjeet-singh-neu/helix-watsonx-agent",
      },
    ],
    image: "",
  },
  {
    title: "JobCopilot",
    date: "Jun 2026",
    description:
      "Paste a job description. Get a resume and cover letter written against it.",
    details:
      "The master resume lives in one profile file. Edits can be typed directly or described in a sentence for the model to apply. Gemini, Claude, or OpenAI can be swapped with an environment variable, and the key stays on the server.",
    tech: ["JavaScript", "Next.js", "LLMs"],
    links: [
      { label: "Live", url: "https://job-copilot-six.vercel.app" },
      {
        label: "GitHub",
        url: "https://github.com/Paramjeet-singh-neu/JobCopilot",
      },
    ],
    image: "",
  },
  {
    title: "WorkLog",
    date: "May 2026",
    description:
      "Discord bot that turns shipped work, blockers, and review requests into a ranked feed.",
    details:
      "Members post with slash commands and stay in chat. Blockers are embedded and matched to people who listed those skills. Comments and kudos work from Discord and the web. A Monday digest summarizes the week.",
    tech: ["Python", "Discord.py", "FastAPI", "Next.js", "pgvector"],
    links: [
      { label: "GitHub", url: "https://github.com/Paramjeet-singh-neu/WorkLog" },
    ],
    image: "",
  },
  {
    title: "ShipVote",
    date: "Jul 2026",
    description:
      "Cohort workspace for projects and tasks, plus a board that makes a weekly ship visible.",
    details:
      "Email accounts, projects, and a todo-to-done workflow are stored in Supabase. The board adds a commitment wall, kudos on shipped work, and a dock-your-ship flow for the weekly build.",
    tech: ["React", "Supabase", "Vite"],
    links: [
      { label: "Live", url: "https://ship-vote-three.vercel.app" },
      {
        label: "GitHub",
        url: "https://github.com/Paramjeet-singh-neu/ShipVote",
      },
    ],
    image: "",
  },
  {
    title: "Capability Replay",
    date: "Sep 2026",
    description:
      "A computer-use agent learns a workflow once, then replays it with no model on the path.",
    details:
      "Discovery writes a typed capability. Later runs follow that contract. The practice target is a legacy screen whose element IDs change on every boot, with injected faults and a second tenant that does not match the first.",
    tech: ["Python", "Playwright"],
    links: [
      {
        label: "GitHub",
        url: "https://github.com/Paramjeet-singh-neu/computer-use-capability-replay",
      },
    ],
    image: "",
  },
  {
    title: "LockIn.AI",
    date: "Mar 2026",
    badge: "Frontiers GenAI Hackathon",
    description:
      "A time coach that proposes deep-work blocks from calendar and habit signals.",
    details:
      "Onboarding captures role, goals, and chronotype. Optional calendar and screen-time signals feed a weekly schedule, and every suggestion waits for a person to approve it.",
    tech: ["JavaScript", "LLMs"],
    links: [
      {
        label: "GitHub",
        url: "https://github.com/Paramjeet-singh-neu/GenerationalHackers",
      },
    ],
    image: "/images/projects/lockin.png",
  },
  {
    title: "MBTA × Weather",
    date: "May 2026",
    badge: "PyData Boston",
    description:
      "Notebook on how regularly MBTA trains are scheduled, set next to a year of Boston weather.",
    details:
      "Headway regularity is the coefficient of variation across seven rapid-transit routes. On the May 23, 2026 pull, Red was the least regular line and Blue improved the most from the day before. This is the published schedule, not live delays.",
    tech: ["Python", "marimo", "MBTA API", "NOAA"],
    links: [
      {
        label: "GitHub",
        url: "https://github.com/Paramjeet-singh-neu/CursorBoston-PyDataDataScienceHack",
      },
    ],
    image: "",
  },
  {
    title: "IMDb Analytics",
    date: "Nov – Dec 2025",
    description:
      "Medallion warehouse over seven IMDb datasets, from raw files to a dashboard.",
    details:
      "Bronze and silver land in Databricks. The gold model in Snowflake uses conformed dimensions, SCD2, and surrogate keys, including an ISO-639 language map. Power BI and Tableau cover ratings, cast, regional releases, and episodes.",
    tech: ["Databricks", "PySpark", "Snowflake", "Power BI", "Tableau"],
    links: [
      { label: "GitHub", url: "https://github.com/Paramjeet-singh-neu/IMBD" },
    ],
    image: "/images/imdb-analytics.png",
  },
  {
    title: "Chicago & Dallas Food Inspections",
    date: "Oct 2025",
    description:
      "One warehouse for two cities' food-inspection files, including more than 2 million records.",
    details:
      "The silver layer checks nulls, ZIP codes, and one violation row per inspection, with a cap on Dallas violations. Facts and dimensions cover facility, violation, location, and risk. Power BI reads the unified model.",
    tech: ["Databricks", "PySpark", "Power BI", "Alteryx"],
    links: [
      {
        label: "GitHub",
        url: "https://github.com/Paramjeet-singh-neu/Food-Inspections-DW-Project",
      },
    ],
    image: "/images/projects/food-inspections.png",
  },
  {
    title: "LA Crime Analysis",
    date: "Nov 2025",
    description:
      "Pipeline from raw LA crime files to maps of where incidents cluster.",
    details:
      "Profiling flags nulls, outliers, and coordinates that cannot be mapped. Bronze and silver validate dates and lat/long. Snowflake holds the conformed gold model behind geospatial dashboards. Group project.",
    tech: ["Databricks", "PySpark", "Snowflake", "Power BI", "Tableau"],
    links: [
      {
        label: "GitHub",
        url: "https://github.com/prathushp/End-to-End-LA-Crime-Analytics_Group4",
      },
    ],
    image: "/images/projects/la-crime.png",
  },
  {
    title: "SpecHunt",
    date: "Oct – Dec 2024",
    description:
      "Laptop and gadget comparison site with buying guides for students, gamers, and professionals.",
    details:
      "Side-by-side specs, reviews, and search sit on a JavaScript front end backed by REST APIs for products, ratings, and login. Built with a four-person team.",
    tech: ["JavaScript", "HTML", "CSS", "REST APIs"],
    links: [
      {
        label: "GitHub",
        url: "https://github.com/Paramjeet-singh-neu/SpecHunt",
      },
    ],
    image: "/images/spechunt.png",
  },
  {
    title: "BigQuery Release Pulse",
    date: "Jun 2026",
    description:
      "Reader for BigQuery release notes that can draft a post without blowing past 280 characters.",
    details:
      "A Flask parser splits each day's notes into features, changes, deprecations, and fixes. The composer offers short, standard, and hype templates, then opens Twitter's intent page. Results are cached for ten minutes.",
    tech: ["Python", "Flask", "BeautifulSoup"],
    links: [
      {
        label: "GitHub",
        url: "https://github.com/Paramjeet-singh-neu/Paramjeet-event-talks-app",
      },
    ],
    image: "",
  },
  {
    title: "Food Delivery System",
    date: "Feb – Apr 2025",
    description:
      "SQL Server schema for orders, with the workflow encoded in procedures, triggers, and functions.",
    details:
      "The database tracks an order through to a review instead of leaving that path in application code.",
    tech: ["SQL Server", "T-SQL", "Power BI"],
    links: [
      {
        label: "GitHub",
        url: "https://github.com/Paramjeet-singh-neu/food-delivery-database-system",
      },
    ],
    image: "/images/projects/food-delivery.png",
  },
  {
    title: "Text Encoding Pipeline",
    date: "Jan 2026",
    description:
      "Java pipeline that turns Project Gutenberg books into token IDs and back again.",
    details:
      "File reading, cleanup, and the vocabulary are separate steps. The dictionary is written to disk. Headers, footers, and unknown tokens are handled on the way in.",
    tech: ["Java"],
    links: [
      {
        label: "GitHub",
        url: "https://github.com/Paramjeet-singh-neu/text-encoder-decoder-JAVA-",
      },
    ],
    image: "/images/projects/text-encoding.png",
  },
];

export const skillCategories: SkillCategory[] = [
  {
    name: "Languages",
    skills: ["Python", "Java", "SQL", "JavaScript", "Scala", "C#"],
    emphasis: ["Python", "SQL", "Java"],
  },
  {
    name: "LLMs & AI Frameworks",
    skills: [
      "LangChain",
      "OpenAI API",
      "Azure OpenAI",
      "GPT-4 / 4o",
      "TwelveLabs (Marengo, Pegasus)",
      "FAISS",
      "RAG",
      "Prompt Engineering",
      "Agentic AI",
      "Akka Actor Model",
    ],
    emphasis: ["LangChain", "RAG", "Azure OpenAI", "GPT-4 / 4o"],
  },
  {
    name: "ML & Data Science",
    skills: [
      "PyTorch",
      "scikit-learn",
      "Computer Vision",
      "NLP",
      "Embeddings",
      "Vector Databases",
      "Model Evaluation",
      "Drift Monitoring",
    ],
    emphasis: ["PyTorch", "NLP", "Embeddings"],
  },
  {
    name: "Data Engineering",
    skills: [
      "Databricks",
      "PySpark",
      "Snowflake",
      "Azure Data Factory",
      "Delta Live Tables",
      "Medallion Architecture",
      "ETL",
      "SCD2",
      "Alteryx",
    ],
    emphasis: ["Databricks", "PySpark", "Snowflake", "Medallion Architecture"],
  },
  {
    name: "Cloud & Infra",
    skills: [
      "Azure (Functions, Cognitive Services, Blob, AI Search)",
      "REST APIs",
      "Flask",
      "Docker",
    ],
    emphasis: ["Azure (Functions, Cognitive Services, Blob, AI Search)"],
  },
  {
    name: "BI & Visualization",
    skills: ["Power BI", "Tableau", "ER/Studio"],
    emphasis: ["Power BI", "Tableau"],
  },
  {
    name: "Tools",
    skills: ["Git", "GitHub", "FiftyOne", "Streamlit", "React", "MongoDB"],
    emphasis: ["Git", "GitHub"],
  },
];

export const awardGroups: AwardGroup[] = [
  {
    label: "Hackathon Wins",
    items: [
      {
        title:
          "🏆 Grand Prize — Voxel51 × TwelveLabs Video Understanding AI Hackathon",
        date: "Apr 2026",
        detail:
          "Won with CoachMe+. Presented at TwelveLabs webinar.",
      },
    ],
  },
  {
    label: "Recognition",
    items: [
      {
        title: "🏅 MGEN Award — Program Director Award",
        subtitle:
          "Northeastern University College of Engineering · 2026",
        detail:
          "Recognized across the College of Engineering's graduate programs for sustained contribution throughout the MS program.",
      },
      {
        title: "Cursor Boston — Open Source Contributor",
        date: "May 2026",
        detail:
          "Recognized for community participation and open source contributions.",
      },
    ],
  },
];

/** Wraps numbers and % metrics in markup for accent styling */
export function emphasizeMetrics(text: string): string {
  return text.replace(
    /(\d+(?:\.\d+)?%?\+?|\$[\d.]+(?:\s*per\s+\w+)?|≤\d+)/g,
    "<strong class='metric'>$1</strong>"
  );
}
