const projectsData = [
  {
    "title": "Re-imagining the Google File System (GFS)",
    "titleUrl": "https://github.com/reimagining-gfs/main-repo",
    "imageSrc": "images/projects/gfs.svg",
    "imageAlt": "Architecture diagram: a client, the master, and replicated chunkservers",
    "description": "Designed and implemented a fault-tolerant, high-throughput replica of the Google File System (GFS) from scratch, building a master–chunkserver architecture supporting concurrent reads, writes, and atomic mutations. Engineered exactly-once record-append semantics via a custom 2PC protocol integrated with chunk versioning and idempotency IDs, ensuring strictly ordered, duplicate-free appends under retries and partial failures.",
    "links": [
      { "label": "github", "url": "https://github.com/reimagining-gfs/main-repo" }
    ]
  },
  {
    "title": "ModelHub: ML training and deployment platform",
    "titleUrl": "https://github.com/FlightVin/few-software-engineering-projects",
    "imageSrc": "images/projects/modelhub.svg",
    "imageAlt": "Architecture diagram: a client connecting user, repository and model management services",
    "description": "Architected an application for model training, experiment tracking, and logging, implementing chunked file transfer protocols for large dataset handling and conducting comparative analysis of monolithic vs. microservices architectures. Developed an automated pipeline leveraging LLMs for design smell detection and refactoring, integrating continuous analyses that generate pull requests with metrics-driven code improvements and architectural recommendations.",
    "links": [
      { "label": "github", "url": "https://github.com/FlightVin/few-software-engineering-projects" }
    ]
  },
  {
    "title": "LLRacket: Racket-like language compiler targeting LLVM",
    "titleUrl": "https://github.com/FlightVin/racket-compiler",
    "imageSrc": "images/projects/llracket.svg",
    "imageAlt": "Abstract syntax tree for (let ([x 5]) (+ x 1))",
    "description": "Built a compiler in C++ for a statically typed, Racket-like language that lowers to LLVM IR, with hand-written lexing, parsing, semantic analysis, and code generation stages. Implemented static type checking with context-driven type inference, lexically scoped mutable variables, while loops, fixed-size vectors, and first-class functions with mutual recursion, validated against a suite of 180+ test programs including expected type-error cases.",
    "links": [
      { "label": "github", "url": "https://github.com/FlightVin/racket-compiler" }
    ]
  }
];
