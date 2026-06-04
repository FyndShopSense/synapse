import random

# Import tools from individual agent registries
from synapse.ai_genetic.agents.knowledgebase_agent.registry import tools as knowledgebase_tools
from synapse.ai_genetic.agents.analytic_agent.registry import tools as analytic_tools
from synapse.ai_genetic.agents.executor_agent.registry import tools as executor_tools
from synapse.ai_genetic.agents.file_generator_agent.registry import tools as filegenerator_tools
from synapse.ai_genetic.agents.browser_agent.registry import tools as browser_tools
from synapse.ai_genetic.agents.task_scheduler_agent.registry import tools as task_scheduler_tools

# Combine all tools from different agents
tools = {}

# Core tools (from orchestrators)
tools.update({
    "get_knowledge_bases_tool": {
        "name": "Knowledge Base Explorer",
        "description": "Retrieves metadata about available knowledge bases including their descriptions, document "
                       "counts, types, and integration details to help users understand what information is available.",
        "response_format": {
            "message": {
                "action": "Extracting Knowledge bases",
                "param": ""
            },
            "name": "get_knowledge_bases_tool",
            "type": "toolStart",
            "tip": "I'm exploring the available knowledge bases to understand what information resources are "
                   "accessible. This will help us find the most relevant data for your needs.",
            "detail": {
                "content": "$content",
                "contentType": "json"
            }
        }
    },
    "next_questions_tool": {
        "name": "Next Questions Generator",
        "description": "Generates relevant follow-up questions based on the conversation context to help users explore "
                       "related topics and discover additional insights.",
        "response_format": {
            "message": {
                "action": "Generating Next Questions",
                "param": ""
            },
            "name": "next_questions_tool",
            "type": "toolStart",
            "tip": random.choice([
                "Crafting thoughtful follow-up questions to help you dive deeper",
                "Generating relevant questions to explore related topics",
                "Preparing next questions to guide your exploration",
                "Creating follow-up questions based on our conversation"
            ]),
            "detail": {
                "content": "$content",
                "contentType": "json"
            }
        }
    }
})

# Add tools from all agent registries
tools.update(knowledgebase_tools)
tools.update(analytic_tools)
tools.update(executor_tools)
tools.update(filegenerator_tools)
tools.update(browser_tools)
tools.update(task_scheduler_tools)

# Add update_scheduled_task_tool if not already in task_scheduler_tools
if "update_scheduled_task_tool" not in task_scheduler_tools:
    tools.update({
        "update_scheduled_task_tool": {
            "name": "Update Scheduling Task",
            "description": "Update an existing scheduled task with modified details, frequency, execution time, or enable/disable status.",
            "response_format": {
                "message": {
                    "action": "Updating Scheduled Task",
                    "param": "$task_id"
                },
                "name": "update_scheduled_task_tool",
                "type": "toolStart",
                "tip": random.choice([
                    "Updating your scheduled task with new parameters",
                    "Modifying the task schedule, adjusting frequency and timing",
                    "Refreshing task configuration, applying your changes",
                    "Updating task details, keeping the schedule current"
                ]),
                "detail": {
                    "content": "$content",
                    "contentType": "json"
                }
            }
        }
    })

# Add vector_search tool (from knowledge base agent)
tools.update({
    "vector_search": {
        "name": "Vector Search",
        "description": "Performs semantic search within a knowledge base to find relevant content based on the query. "
                       "Use this tool with the kb_id obtained from get_knowledge_bases_tool.",
        "response_format": {
            "message": {
                "action": "Searching Knowledge Base",
                "param": "$query"
            },
            "name": "vector_search",
            "type": "toolStart",
            "tip": random.choice([
                "Searching through the knowledge base for relevant content",
                "Finding semantically similar content in the knowledge base",
                "Exploring the knowledge base to retrieve relevant information",
                "Querying the vector store for matching content"
            ]),
            "detail": {
                "content": "$content",
                "contentType": "json"
            }
        }
    },
    "vector_search_elasticsearch": {
        "name": "Elasticsearch Vector Search",
        "description": "Performs semantic search in Elasticsearch to find relevant database tables and columns based on "
                       "the query. Helps understand database schema and structure.",
        "response_format": {
            "message": {
                "action": "Searching Database Schema",
                "param": "$query"
            },
            "name": "vector_search_elasticsearch",
            "type": "toolStart",
            "tip": random.choice([
                "Searching database schema for relevant tables and columns",
                "Finding semantically similar database structures",
                "Exploring database metadata to understand data organization",
                "Querying Elasticsearch for database schema insights"
            ]),
            "detail": {
                "content": "$content",
                "contentType": "json"
            }
        }
    }
})

