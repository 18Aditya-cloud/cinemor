/**
 * Every guided tour and help article of the User Guide, in one place.
 *
 * A step points at an element through its `data-tour` name (target: 'create-project' finds
 * [data-tour="create-project"]). Change the look of a page freely: as long as the element keeps its data-tour, the
 * tour still finds it. A step whose element is not on the page (removed, empty state, phone layout) is skipped, so a
 * tour never gets stuck. Sidebar links are named automatically: 'nav:/dashboard/projects' (the labelled menu) with
 * 'rail:/dashboard/projects' (the icon rail) used when the menu is tucked away. 'a|b' means "a, or else b".
 *
 * Kinds of tours:
 *   welcome  starts by itself the first time someone opens their dashboard home (once per account type)
 *   page     starts by itself the first time a page is opened (if "Show a tour..." is on)
 * Both can be replayed any time from the User Guide.
 *
 * `place` (optional): where the card sits next to the element: right | left | bottom | top (default: the side with
 * the most room).
 */

// account type, from the dashboard's home address (DashboardLayout's `home`)
export const ROLE_BY_HOME = {
  '/dashboard': 'individual',
  '/organization': 'organization',
  '/team-leader': 'teamLeader',
  '/employee': 'employee',
  '/client': 'client',
};

const GUIDE_STEP = {
  target: 'guide',
  title: 'Help is always here',
  body: 'Open User Guide to replay this tour, take the tour of any page, or read quick answers to common questions.',
  place: 'bottom',
};
const SEARCH_STEP = {
  target: 'search|rail-search',
  title: 'Jump anywhere',
  body: 'Press Ctrl K (⌘ K on a Mac) to find any page or project and go straight to it.',
  place: 'right',
};

// a project's module pages, for creators (/dashboard/projects/:id/...) and employees (/employee/projects/:id/...)
const MODULE = (part) => new RegExp(`^/(dashboard|employee)/projects/\\d+/${part}`);
const STAGE_STEP = {
  target: 'stage-bar',
  title: 'Your stage',
  body: 'This is the stage you are working on. When the work is ready, submit it here for review; an approved stage is locked.',
  place: 'bottom',
};

export const TOURS = [
  /* ------------------------------------------------------------------ welcome tours */
  {
    id: 'welcome-individual',
    kind: 'welcome',
    roles: ['individual'],
    home: '/dashboard',
    title: 'Dashboard basics',
    description: 'Projects, Quick Create, Library, Clients and search.',
    intro: {
      title: 'Welcome to Cinemor AI',
      body: 'Take a quick tour of your workspace: where your projects live, what Quick Create does, and where to find help.',
    },
    steps: [
      {
        target: 'create-project',
        title: 'Start here: Create Project',
        body: 'A project holds one film: its story, storyboard, characters, places, sketches and clips. Make your first one from here.',
        place: 'bottom',
      },
      {
        target: 'overview-stats',
        title: 'Your workspace at a glance',
        body: 'How many projects you have, what is in production, your next deadline and your clients. These update as you work.',
        place: 'bottom',
      },
      {
        target: 'overview-quick',
        title: 'Quick Create',
        body: 'Need just one thing? Make a short video, character, location, image, story, avatar video or audio without starting a project.',
      },
      {
        target: 'nav:/dashboard/projects',
        title: 'My Projects',
        body: 'Every project with its client, dates and status. Open one to build the film layer by layer, or in one click.',
        place: 'right',
      },
      {
        target: 'nav:/dashboard/library',
        title: 'Library',
        body: 'Everything you make with Quick Create is kept here for 30 days. Open it, download it or delete it.',
        place: 'right',
      },
      {
        target: 'nav:/dashboard/clients',
        title: 'Clients',
        body: 'The people you make projects for. Add a client once, then choose them when you create a project.',
        place: 'right',
      },
      SEARCH_STEP,
      GUIDE_STEP,
    ],
    finish: {
      title: "You're all set",
      body: 'Next, create your first project. When you open it, a short tour shows how a film is built: Story, Storyboard, Characters and Locations, Sketches, then AI Animation.',
      cta: { label: 'Create my first project', to: '/dashboard/projects/new' },
    },
  },
  {
    id: 'welcome-organization',
    kind: 'welcome',
    roles: ['organization'],
    home: '/organization',
    title: 'Studio basics',
    description: 'Setting up your studio, your team, clients and projects.',
    intro: {
      title: 'Welcome to your studio on Cinemor AI',
      body: 'A quick tour of where you set up your team, your clients and your projects.',
    },
    steps: [
      {
        target: 'org-start',
        title: 'Set up in a few steps',
        body: 'Follow this list from the top: add your tools, create job roles, invite your team, add a client, then create a project.',
      },
      {
        target: 'overview-stats',
        title: 'Your studio at a glance',
        body: 'Ongoing projects, invitations waiting, your team and your clients.',
        place: 'bottom',
      },
      {
        target: 'nav:/organization/projects',
        title: 'All Projects',
        body: 'Create projects with a client, a Team Leader, a start date and a deadline, and follow every one of them here.',
        place: 'right',
      },
      {
        target: 'nav:/organization/employees',
        title: 'Your team',
        body: 'Everyone who joined: their job roles, their project limit, and who is a Team Leader or a Reviewer.',
        place: 'right',
      },
      {
        target: 'nav:/organization/job-roles',
        title: 'Job Roles',
        body: 'A job role decides which parts of Cinemor someone can work on (Story, Storyboard, Characters...) and which tools they use.',
        place: 'right',
      },
      {
        target: 'nav:/organization/invitations',
        title: 'Invitations',
        body: 'Invite people by email with a job role, and see who has not joined yet.',
        place: 'right',
      },
      {
        target: 'nav:/organization/clients',
        title: 'Clients',
        body: 'Your clients, and their access to the client portal where they watch and approve films.',
        place: 'right',
      },
      {
        target: 'org-activity',
        title: 'Recent activity',
        body: 'Everything your team changes shows here: projects, invitations, approvals and more.',
      },
      GUIDE_STEP,
    ],
    finish: {
      title: "You're all set",
      body: 'Start with the first step of the list on your Overview. You can replay this tour from User Guide whenever you like.',
    },
  },
  {
    id: 'welcome-team-leader',
    kind: 'welcome',
    roles: ['teamLeader'],
    home: '/team-leader',
    title: 'Team Leader basics',
    description: 'Your projects, your team and your own work.',
    intro: {
      title: 'Welcome, Team Leader',
      body: 'A quick tour of how you run your projects and your team.',
    },
    steps: [
      {
        target: 'overview-stats',
        title: 'Your projects in numbers',
        body: 'What is not started, ongoing, delayed and done.',
        place: 'bottom',
      },
      {
        target: 'tl-latest',
        title: 'Your latest projects',
        body: 'Open a project to start it, build its team, follow its stages and talk to the client.',
      },
      {
        target: 'nav:/team-leader/projects',
        title: 'My Projects',
        body: 'Every project you lead, with its dates. A project past its deadline shows how many days it is late.',
        place: 'right',
      },
      {
        target: 'nav:/team-leader/team',
        title: 'Team',
        body: 'The people you can add to your projects, with their job roles and how many projects they already have.',
        place: 'right',
      },
      {
        target: 'nav:/employee',
        title: 'My Work',
        body: 'The stages you work on or review yourself, like any member of the team.',
        place: 'right',
      },
      GUIDE_STEP,
    ],
    finish: {
      title: "You're all set",
      body: 'Open a project to start it and add your team.',
    },
  },
  {
    id: 'welcome-employee',
    kind: 'welcome',
    roles: ['employee'],
    home: '/employee',
    title: 'My Work basics',
    description: 'What to do next, your reviews and your projects.',
    intro: {
      title: 'Welcome to Cinemor AI',
      body: 'A quick tour of where your work is and how reviews work.',
    },
    steps: [
      {
        target: 'overview-stats',
        title: 'Your work in numbers',
        body: 'Your projects, what is waiting for you, and what is in review.',
        place: 'bottom',
      },
      {
        target: 'emp-next',
        title: 'Up next',
        body: 'The stages you can work on now, and the changes reviewers asked of you. Start here every day.',
      },
      {
        target: 'emp-sent',
        title: 'Sent for review',
        body: 'Work you submitted and who is reviewing it.',
      },
      {
        target: 'nav:/employee/reviews',
        title: 'Reviews',
        body: 'Work others sent to you to review: approve it, or ask for changes with a comment.',
        place: 'right',
      },
      {
        target: 'nav:/employee/projects',
        title: 'My Projects',
        body: 'Every project you are on. Each story moves through six stages: Story, Storyboard, Characters and Locations, Sketches, AI Animation.',
        place: 'right',
      },
      GUIDE_STEP,
    ],
    finish: {
      title: "You're all set",
      body: 'Open a project from Up next to start your first stage.',
    },
  },
  {
    id: 'welcome-client',
    kind: 'welcome',
    roles: ['client'],
    home: '/client',
    title: 'Client portal basics',
    description: 'Your projects, films to approve, downloads and messages.',
    intro: {
      title: 'Welcome to your client portal',
      body: 'A quick tour of where to watch your films, approve them and talk to the studio.',
    },
    steps: [
      {
        target: 'overview-stats',
        title: 'At a glance',
        body: 'Your projects and what is waiting for you.',
        place: 'bottom',
      },
      {
        target: 'client-ready',
        title: 'Ready for you',
        body: 'Films the studio finished. Watch them, then approve or ask for changes.',
      },
      {
        target: 'client-projects|nav:/client/projects',
        title: 'Your projects',
        body: 'Open a project to see its approved story, storyboard, characters and places. Your studio adds them here.',
      },
      {
        target: 'nav:/client/downloads',
        title: 'Downloads',
        body: 'Every finished film, ready to download.',
        place: 'right',
      },
      {
        target: 'nav:/client/messages',
        title: 'Messages',
        body: 'Write to your Team Leader. You get an answer here.',
        place: 'right',
      },
      GUIDE_STEP,
    ],
    finish: {
      title: "You're all set",
      body: 'When a film is ready, you will find it under Ready for you.',
    },
  },

  /* ------------------------------------------------------------------ page tours */
  {
    id: 'page-project',
    kind: 'page',
    roles: ['individual'],
    match: /^\/dashboard\/projects\/\d+$/,
    where: 'a project page',
    title: 'Inside a project',
    description: 'Layer by layer or one click, the production line and your stories.',
    steps: [
      { target: 'project-build', title: 'How do you want to build?', body: 'Layer by layer: you make each part yourself (story, storyboard, characters...). One-click: describe it once and get a finished film.', place: 'bottom' },
      { target: 'project-line', title: 'The production line', body: 'Six modules, in order: Story, Storyboard, Characters, Locations, Sketches, AI Animation. Each one opens when the one before has work in it.' },
      { target: 'project-stories', title: 'Stories', body: 'A project can have several stories. Each one goes through the modules on its own.' },
      { target: 'project-status', title: 'Status', body: 'Mark the project Pending, Active, Completed or Aborted.', place: 'bottom' },
      { target: 'project-side', title: 'Progress and timeline', body: 'How far the project is, and what happened recently.', place: 'left' },
    ],
  },
  {
    id: 'page-employee-project',
    kind: 'page',
    roles: ['employee', 'teamLeader'],
    match: /^\/employee\/projects\/\d+$/,
    where: 'a project page (My Work)',
    title: 'Working on a project',
    description: 'What is ready for you, every story and its stages, your team.',
    steps: [
      { target: 'emp-ready', title: 'Ready for you', body: 'Stages you can work on, changes asked of you, and work waiting for your review, each with its buttons.' },
      { target: 'emp-stories', title: 'All stories', body: 'Each story with its six stages as a bar. Open a line to see every stage and what you can do there.' },
      { target: 'emp-team', title: 'Who does what', body: 'The people on this project, the stages they work on and the ones they review.', place: 'left' },
    ],
  },
  {
    id: 'page-tl-project',
    kind: 'page',
    roles: ['teamLeader'],
    match: /^\/team-leader\/projects\/\d+$/,
    where: 'a project page (Team Leader)',
    title: 'Leading a project',
    description: 'Start the project, build the team, talk to the client.',
    steps: [
      { target: 'tl-status', title: 'Start and finish', body: 'Start the project when the team is ready; mark it completed or aborted at the end.', place: 'bottom' },
      { target: 'tl-tabs', title: 'Team, stages and client', body: 'Add people with one or more of their job roles, add reviewers, follow the stages and reply to the client.', place: 'bottom' },
    ],
  },
  {
    id: 'page-story',
    kind: 'page',
    roles: ['individual', 'employee', 'teamLeader'],
    match: MODULE('story/(new|\\d+)$'),
    where: 'the Story page',
    title: 'Writing a story',
    description: 'The story brief, the AI model and the chat.',
    steps: [
      STAGE_STEP,
      { target: 'story-brief', title: 'The story brief', body: 'Language, genre, style, tone, length, characters and more. Cinemor follows it when it writes.', place: 'right' },
      { target: 'story-model', title: 'AI model', body: 'Choose which AI model writes the story.', place: 'bottom' },
      { target: 'story-composer', title: 'Describe your idea', body: 'Type your story idea and send it. To change the story later, just say what to change here.', place: 'top' },
      { target: 'story-actions', title: 'Chats, editing and export', body: 'Open your other story chats, edit the story by hand, or export it.', place: 'bottom' },
    ],
  },
  {
    id: 'page-storyboard',
    kind: 'page',
    roles: ['individual', 'employee', 'teamLeader'],
    match: MODULE('storyboard'),
    where: 'the Storyboard page',
    title: 'The storyboard',
    description: 'Make it with AI, then read and edit its scenes.',
    steps: [
      STAGE_STEP,
      { target: 'storyboard-start', title: 'Make the storyboard', body: 'Cinemor breaks your story into scenes, characters and places. You can also upload a storyboard.' },
      { target: 'storyboard-head', title: 'Your storyboard', body: 'Its characters, locations and scenes in numbers, with Export and Delete.', place: 'bottom' },
      { target: 'storyboard-tabs', title: 'Scenes and dialogue', body: 'Switch between characters, relations and scenes. Every dialogue line has an Edit button.', place: 'bottom' },
    ],
  },
  {
    id: 'page-characters',
    kind: 'page',
    roles: ['individual', 'employee', 'teamLeader'],
    match: MODULE('(characters|environment)'),
    where: 'Character or Environment Studio',
    title: 'Characters and places',
    description: 'Profiles and master images.',
    steps: [
      STAGE_STEP,
      { target: 'studio-cast', title: 'Pick one', body: 'Every character (or place) of the story. Open one to give it a profile and an image.' },
      { target: 'studio-profile', title: 'The profile', body: 'Add your own notes, then make the profile with AI.', place: 'right' },
      { target: 'studio-identity', title: 'Details', body: 'Face, hair, body and outfit (or the look of a place), filled in by the profile.' },
      { target: 'studio-image', title: 'Master image', body: 'Make the image with AI or upload your own, then download it. It keeps the look the same in every scene.', place: 'left' },
    ],
  },
  {
    id: 'page-sketches',
    kind: 'page',
    roles: ['individual', 'employee', 'teamLeader'],
    match: MODULE('sketches'),
    where: 'Sketch Studio',
    title: 'Sketches',
    description: 'A sketch of every scene.',
    steps: [
      STAGE_STEP,
      { target: 'sketch-scenes', title: 'Every scene', body: 'Open a scene to make its sketch, or make them all at once.' },
      { target: 'sketch-card', title: 'The sketch', body: 'Make it again, upload your own image, download it or delete it.', place: 'left' },
    ],
  },
  {
    id: 'page-animation',
    kind: 'page',
    roles: ['individual', 'employee', 'teamLeader'],
    match: MODULE('animation'),
    where: 'the AI Animation page',
    title: 'AI Animation',
    description: 'Clips for every scene, joined into one film.',
    steps: [
      STAGE_STEP,
      { target: 'anim-controls', title: 'Make the clips', body: 'Choose the video model and Every scene or Chosen scenes, then Make the clips.', place: 'left' },
      { target: 'anim-player', title: 'Your film', body: 'When every scene has a clip they are joined into one film. Watch it and download it here.', place: 'right' },
      { target: 'anim-scenes', title: 'Scene by scene', body: 'Each scene shows its sketch and its clip. Remake one, then join the clips again.' },
    ],
  },
  {
    id: 'page-one-click',
    kind: 'page',
    roles: ['individual'],
    match: /^\/dashboard\/projects\/\d+\/generate$/,
    where: 'the One-click page',
    title: 'One-click film',
    description: 'One idea or script in, a finished film out.',
    steps: [
      { target: 'oneclick-prompt', title: 'Describe it once', body: 'Write your idea, or add a script or document. Cinemor makes the story, characters, places, scenes and the film.', place: 'bottom' },
      { target: 'oneclick-sources', title: 'Your material', body: 'Files you added (a script, a PDF, notes) are read and used for the film.' },
      { target: 'oneclick-length', title: 'Length', body: 'Choose how long the film should be.', place: 'top' },
    ],
  },
  {
    id: 'page-quick-create',
    kind: 'page',
    roles: ['individual'],
    match: /^\/dashboard\/quick-create(\/[a-z-]+)?$/,
    where: 'Quick Create',
    title: 'Quick Create',
    description: 'One picture, story, video or audio, without a project.',
    steps: [
      { target: 'qc-tools', title: 'Pick a tool', body: 'Short video, character, location, image, story, avatar video or audio.', place: 'bottom' },
      { target: 'qc-panel', title: 'Describe it', body: 'Fill in what you want and make it.', place: 'right' },
      { target: 'qc-canvas', title: 'What you made', body: 'Your results appear here and are kept in the Library for 30 days.', place: 'left' },
    ],
  },
];

/* ------------------------------------------------------------------ help articles (short answers) */
const ALL = ['individual', 'organization', 'teamLeader', 'employee', 'client'];
export const ARTICLES = [
  {
    roles: ALL,
    title: "Didn't get the confirmation email?",
    body: 'Look in Spam or Promotions. On the Log in page you can ask for a new link; a link works for 24 hours.',
  },
  {
    roles: ALL,
    title: 'Account locked after wrong passwords',
    body: 'After 5 wrong passwords the account is locked for 15 minutes. Use "Forgot password" on the Log in page to unlock it at once.',
  },
  {
    roles: ALL,
    title: 'Why was I logged out?',
    body: 'Changing your password logs you out on every device. If you do not open Cinemor for 7 days you are also asked to log in again.',
  },
  {
    roles: ALL,
    title: 'Change your name or password',
    body: 'Open Settings (in the menu, or from your picture at the bottom left). Changing the password needs the current one.',
  },
  {
    roles: ALL,
    title: 'Dark or light, and the accent colour',
    body: 'Use Appearance on the left rail, next to the light / dark switch.',
  },
  {
    roles: ['individual'],
    title: 'Layer by layer or One-click?',
    body: 'Layer by layer gives you full control over each part of the film. One-click makes the whole film from one idea or script.',
  },
  {
    roles: ['individual', 'employee', 'teamLeader'],
    title: 'Import a story',
    body: 'On the Story page choose "Import existing story" and upload a TXT or DOCX file (up to 10 MB).',
  },
  {
    roles: ['individual', 'employee', 'teamLeader'],
    title: 'Download the film',
    body: 'On the AI Animation page, once every scene has a clip and the film is joined, use Download film.',
  },
  {
    roles: ['individual'],
    title: '"Too many requests" or a daily limit',
    body: 'AI tools have a limit per minute and per day. Wait a minute and try again; daily limits reset after 24 hours.',
  },
  {
    roles: ['organization'],
    title: 'An invitation did not arrive',
    body: 'Ask the person to check Spam. Invitations last 7 days; on the Invitations page you can cancel one and send a new one.',
  },
  {
    roles: ['organization'],
    title: 'Project dates',
    body: 'The start date can change until the Team Leader starts the project. The deadline can move at any time, never before the start date.',
  },
  {
    roles: ['organization'],
    title: 'Give a client the portal',
    body: 'On the Clients page use Invite in the Client Portal column. The client gets an email and sees only approved work.',
  },
  {
    roles: ['teamLeader'],
    title: 'Reopen an approved stage',
    body: 'In My Work, open the project and Reopen the stage. The stages after it lock again until it is approved again; their work is kept.',
  },
  {
    roles: ['employee', 'teamLeader'],
    title: 'Why is a stage locked?',
    body: 'A stage opens only when the stages before it are approved. Characters and Locations open together.',
  },
  {
    roles: ['employee', 'teamLeader'],
    title: 'Why is Submit turned off?',
    body: 'A stage can be sent only when it has work in it. After a reviewer asks for changes, change the work before sending it again.',
  },
  {
    roles: ['client'],
    title: 'Approve a film or ask for changes',
    body: 'Open the project, watch the film, then Approve film or Ask for changes with a comment. Your Team Leader is told at once.',
  },
];

export const toursFor = (role) => TOURS.filter((t) => t.roles.includes(role));
export const articlesFor = (role) => ARTICLES.filter((a) => a.roles.includes(role));