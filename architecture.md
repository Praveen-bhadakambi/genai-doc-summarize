# Document Summarization Pipeline - AWS Architecture

## 1. Service Selection

**Storage - Amazon S3**
S3 holds uploaded source documents and generated summaries durably and cheaply, with native event triggers (s3:ObjectCreated) that kick off processing without needing a polling mechanism. Versioning and lifecycle policies also let raw uploads age out automatically once summaries are archived.

**Processing - AWS Lambda**
Lambda runs the document parsing, chunking, and token-estimation logic on a per-file basis with no servers to manage, and scales naturally with upload volume. Its pay-per-invocation model fits a workload that is bursty (uploads arrive unevenly) rather than constant.

**AI Model Inference - Amazon Bedrock (Claude)**
Bedrock provides managed, serverless access to Claude without hosting or fine-tuning infrastructure, and handles throughput/quota scaling and model versioning for you. It also keeps data within AWS's compliance boundary, which matters for documents that may contain sensitive content.

**Orchestration - AWS Step Functions**
Step Functions coordinates the multi-stage flow (validate -> chunk -> summarize -> merge -> store) with built-in retry, error handling, and visual execution tracking, which is more maintainable than chaining Lambdas with ad hoc invoke calls. It also makes partial failures (e.g., one chunk's summarization failing) easy to isolate and retry.

**Supporting services:**
- **DynamoDB** - tracks job status and metadata (document ID, chunk count, processing state) for fast lookups without querying S3.
- **API Gateway** - exposes an HTTP endpoint for uploads/status checks if a front-end or external caller needs to trigger the pipeline directly rather than uploading straight to S3.

## 2. Data Flow Diagram

```
[User]
  |  uploads document
  v
[API Gateway] --(or direct upload)--> [S3: raw-documents/]
                                            |
                                 S3 event triggers
                                            v
                                    [Step Functions]
                                            |
                     ------------------------------------------------
                     |                      |                       |
                     v                      v                       v
             [Lambda: Chunker]     [DynamoDB: job status]   [Lambda: Validator]
                     |
                     v
         [Bedrock: Claude - summarize each chunk]
                     |
                     v
            [Lambda: Merge chunk summaries]
                     |
                     v
          [S3: summaries/] --> [DynamoDB: mark complete]
                     |
                     v
         [User notified / fetches summary via API Gateway]
```

## 3. GenAI Model Selection

**Claude (via Amazon Bedrock)** is the chosen model. Its large context window allows most documents to be summarized in a single pass without aggressive chunking, reducing both latency and the coherence loss that comes from merging separately-summarized chunks. Claude's strong instruction-following makes it reliable for constrained output formats (e.g., "summarize in 3 bullet points, under 100 words"), which matters for a pipeline that needs predictable, parseable output. Its training also emphasizes refusing to fabricate content not present in the source - a direct mitigation for the hallucination risk inherent in summarization tasks.

## 4. Cost and Performance Trade-offs

**1. Real-time vs. batch processing**
Decision: **Asynchronous/batch**, via S3 trigger -> Step Functions, rather than a synchronous API that blocks until a summary is ready. Document summarization isn't typically a sub-second user need, and batch processing lets Lambda/Bedrock calls be queued and retried without holding open connections, which is both cheaper and more resilient to transient failures.

**2. Model size vs. accuracy**
Decision: Use a **smaller/faster Claude model tier** for straightforward documents (e.g., short reports) and reserve a larger model only for long or complex documents, detected by a simple length/complexity heuristic before invocation. This avoids paying premium inference cost on every request when a lighter model produces an equally acceptable summary for simple inputs.

**3. Chunked vs. single-pass summarization**
Decision: **Single-pass where the document fits Claude's context window; chunk only when necessary.** Chunking adds complexity (merge logic, risk of losing cross-chunk context) and extra inference calls (cost), so it should be the fallback, not the default - only triggered past the 5,000-token threshold specified in the assignment.