const sourceNames: Record<string, string> = {
  notion: "TeamOS",
  hubspot: "HubSpot",
  jira: "Jira",
  moco: "MOCO",
};

export const mappingStrings = {
  title: "Map clients",
  meta: "Link source records to AIAD clients. Confirm a suggestion or create a client from a record.",
  source: (key: string) => sourceNames[key] ?? key,
  loadFailedTitle: "Could not load the link suggestions.",
  loadFailedBody: "Check your connection and select Retry.",
  suggestionsTitle: "Link suggestions",
  suggestionsCaption: "Suggested links between source records and AIAD clients",
  suggestionsEmpty: "No link suggestions",
  suggestionsEmptyBody: "New suggestions appear here after the next sync.",
  columnSource: "Source record",
  columnClient: "AIAD client",
  columnConfidence: "Confidence",
  columnReason: "Reason",
  columnActions: "Actions",
  confidence: (value: number) => `${Math.round(value * 100)}%`,
  confirm: "Confirm",
  reject: "Reject",
  confirmLabel: (record: string, client: string) =>
    `Confirm link of ${record} to ${client}`,
  rejectLabel: (record: string, client: string) =>
    `Reject link of ${record} to ${client}`,
  confirmed: (record: string, client: string) =>
    `${record} is linked to ${client}.`,
  rejected: (record: string) =>
    `The link for ${record} is rejected. AIAD does not suggest it again.`,
  gone: "This suggestion does not exist anymore. The list is up to date now.",
  decided:
    "Another Admin handled this suggestion already. The list is up to date now.",
  failed: "The change failed. Try again.",
  clientsTitle: "AIAD clients",
  clientsCaption: "AIAD clients with their linked source records",
  clientsEmpty: "No AIAD clients yet",
  clientsEmptyBody:
    "Create a client from an unlinked source record. It appears here.",
  clientsLoadFailedTitle: "Could not load the AIAD clients.",
  columnName: "Client",
  columnLinks: "Linked source records",
  noLinks: "No linked records",
  unlinkedTitle: "Unlinked source records",
  unlinkedCaption: "Source records that no AIAD client links",
  unlinkedEmpty: "No unlinked records",
  unlinkedEmptyBody: "Every source record is linked to a client.",
  unlinkedLoadFailedTitle: "Could not load the unlinked records.",
  columnRecord: "Name",
  createClient: "Create client",
  createLabel: (record: string) => `Create client from ${record}`,
  created: (name: string) => `Client ${name} is created and linked.`,
  alreadyLinked:
    "Another Admin linked this record already. The lists are up to date now.",
  nameTaken: "A client has this name already. The lists are up to date now.",
  recordGone:
    "This record does not exist anymore. The lists are up to date now.",
  recordRejected: "AIAD cannot create a client from this record.",
  linkToClient: "Link to a client",
  linkLabel: (record: string) => `Link to a client for ${record}`,
  linkNoClient: "Create a client first. Then you can link a record to it.",
  linkTitle: "Link to a client",
  linkIntro: (record: string) => `Choose the AIAD client for ${record}.`,
  clientSelectLabel: "AIAD client",
  clientSelectPlaceholder: "Choose a client",
  clientRequired: "Choose a client.",
  link: "Link",
  linked: (record: string, client: string) =>
    `${record} is linked to ${client}.`,
  linkClientGone:
    "This client does not exist anymore. The lists are up to date now.",
  linkRecordGone:
    "This source record does not exist anymore. The lists are up to date now.",
  linkInvalid: "AIAD cannot link this record. Choose a client and try again.",
  rename: "Rename",
  delete: "Delete",
  renameLabel: (client: string) => `Rename ${client}`,
  deleteLabel: (client: string) => `Delete ${client}`,
  renameTitle: "Rename client",
  nameLabel: "Client name",
  nameRequired: "Enter a name.",
  nameTooLong: "Use at most 200 characters.",
  renameNameTaken:
    "An AIAD client has this name already. Enter a different name.",
  save: "Save name",
  cancel: "Cancel",
  renamed: (name: string) => `The client is renamed to ${name}.`,
  deleteTitle: "Delete client",
  deleteBody: (client: string) =>
    `Delete ${client}? Its links and pending suggestions are removed. Its source records show as unlinked again. The projects of this client lose their client.`,
  deleted: (client: string) => `${client} is deleted.`,
  clientGone:
    "This client does not exist anymore. The lists are up to date now.",
};

// Project screen: the shared words come from mappingStrings.
export const projectStrings = {
  title: "Map projects",
  meta: "Link source projects to AIAD projects. Confirm a suggestion or create a project from a source project.",
  suggestionsCaption:
    "Suggested links between source projects and AIAD projects",
  suggestionsEmptyBody: "New suggestions appear here after the next sync.",
  columnSource: "Source project",
  columnProject: "AIAD project",
  confirmLabel: (record: string, project: string) =>
    `Confirm link of ${record} to ${project}`,
  rejectLabel: (record: string, project: string) =>
    `Reject link of ${record} to ${project}`,
  confirmed: (record: string, project: string) =>
    `${record} is linked to ${project}.`,
  projectsTitle: "AIAD projects",
  projectsCaption: "AIAD projects with their linked source projects",
  projectsEmpty: "No AIAD projects yet",
  projectsEmptyBody:
    "Create a project from an unlinked source project. It appears here.",
  projectsLoadFailedTitle: "Could not load the AIAD projects.",
  columnName: "Project",
  columnLinks: "Linked source projects",
  noLinks: "No linked projects",
  unlinkedTitle: "Unlinked source projects",
  unlinkedCaption: "Source projects that no AIAD project links",
  unlinkedEmpty: "No unlinked projects",
  unlinkedEmptyBody: "Every source project is linked to a project.",
  unlinkedLoadFailedTitle: "Could not load the unlinked projects.",
  createProject: "Create project",
  createLabel: (record: string) => `Create project from ${record}`,
  created: (name: string) => `Project ${name} is created and linked.`,
  alreadyLinked:
    "Another Admin linked this project already. The lists are up to date now.",
  nameTaken: "A project has this name already. The lists are up to date now.",
  linkToProject: "Link to a project",
  linkLabel: (record: string) => `Link to a project for ${record}`,
  linkNoProject:
    "Create a project first. Then you can link a source project to it.",
  linkIntro: (record: string) => `Choose the AIAD project for ${record}.`,
  projectSelectLabel: "AIAD project",
  projectSelectPlaceholder: "Choose a project",
  projectRequired: "Choose a project.",
  linked: (record: string, project: string) =>
    `${record} is linked to ${project}.`,
  linkProjectGone:
    "This project does not exist anymore. The lists are up to date now.",
  linkInvalid:
    "AIAD cannot link this source project. Choose a project and try again.",
  linkRecordGone:
    "This source project does not exist anymore. The lists are up to date now.",
};

export const peopleStrings = {
  title: "Map people",
  meta: "AIAD links people across Entra ID, MOCO and Jira by email. Set the identities of a person by hand when the match fails.",
  listTitle: "Unmatched people",
  caption: "People with an identity in fewer than two sources",
  empty: "No unmatched people",
  emptyBody: "Every person has identities in at least two sources.",
  loadFailedTitle: "Could not load the unmatched people.",
  columnName: "Name",
  columnEmail: "Email",
  columnSources: "Linked sources",
  noSources: "None",
  setIdentities: "Set identities",
  setLabel: (name: string) => `Set identities for ${name}`,
  dialogIntro: (name: string) =>
    `Enter the ID of ${name} in each source. Leave a field empty to skip that source. A save replaces the earlier manual links of this person. Enter every ID again, also for a source that is already linked.`,
  currentSources: (sources: string) => `Sources linked now: ${sources}.`,
  noEmail: "No email",
  idLabel: (source: string) => `${source} ID`,
  idRequired: "Enter at least one ID.",
  idTooLong: "Use at most 200 characters.",
  save: "Save identities",
  cancel: "Cancel",
  saved: (name: string) => `The identities of ${name} are saved.`,
  gone: "This person does not exist anymore. The list is up to date now.",
  unknown:
    "AIAD does not know one of these IDs yet. Check the IDs. Try again after the next sync.",
};
