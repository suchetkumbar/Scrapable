// Friendly names for the generated API types. Edit the backend schemas, not these.
import type { components } from "./schema.gen";

type Schemas = components["schemas"];

export type ScrapeRequest = Schemas["ScrapeRequest"];
export type ScrapeResult = Schemas["ScrapeResponse"];
export type ScrapeJobStatus = Schemas["ScrapeJobStatusResponse"];
export type StoredResult = Schemas["StoredResultResponse"];
export type BackendHealth = Schemas["HealthResponse"];
export type ResultSummary = Schemas["ResultSummary"];
export type ResultList = Schemas["ResultListResponse"];
export type ActiveJobs = Schemas["ActiveJobsResponse"];
export type Dataset = Schemas["Dataset"];
export type DatasetColumn = Schemas["DatasetColumn"];
export type DatasetValue = Dataset["rows"][number][string];
export type RecipeField = Schemas["RecipeField"];
export type RecipeInput = Schemas["RecipeInput"];
export type Recipe = Schemas["RecipeResponse"];
export type RecipeTemplate = Schemas["RecipeTemplate"];
export type MonitorInput = Schemas["MonitorInput"];
export type Monitor = Schemas["MonitorResponse"];
export type MonitorRun = Schemas["MonitorRunResponse"];
export type MonitorRunDiff = Schemas["RunDiffResponse"];
export type User = Schemas["UserResponse"];
export type Me = Schemas["MeResponse"];
export type AuthProviders = Schemas["AuthProviders"];
export type ApiKey = Schemas["ApiKeyResponse"];
export type ApiKeyCreated = Schemas["ApiKeyCreatedResponse"];
export type Usage = Schemas["UsageResponse"];

export type ScrapedLink = Schemas["ScrapedLink"];
export type ScrapedImage = Schemas["ScrapedImage"];
export type ScrapedMeta = Schemas["ScrapedMeta"];
export type ScrapedTable = Schemas["ScrapedTable"];
export type ClassificationResult = Schemas["ClassificationReport"];
export type PaginationReport = Schemas["PaginationReport"];
export type PaginationCandidate = Schemas["PaginationCandidate"];

export type PaginationMode = ScrapeRequest["paginationMode"] & string;
export type ScrapeJobState = ScrapeJobStatus["state"];

export const TERMINAL_JOB_STATES: ReadonlySet<ScrapeJobState> = new Set(["completed", "failed", "cancelled"]);
