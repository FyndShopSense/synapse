from typing import AsyncGenerator
from datetime import datetime
from string import Template

from langchain_core.messages import SystemMessage
from langchain_core.tools import BaseTool
from langchain_core.language_models.chat_models import BaseChatModel
from langgraph.prebuilt import create_react_agent

from synapse.ai_genetic.agents.knowledgebase_agent.tools.instruction_tools import get_instructions
from synapse.ai_genetic.agents.knowledgebase_agent.tools.kb_search_tools import (
    connect_and_get_knowledge_bases,
    get_vector_search_tool,
)
from synapse.ai_genetic.agents.analytic_agent.tools.bigquery_tools import (
    connect_and_describe_table,
    connect_and_execute_query,
)
from synapse.ai_genetic.agents.analytic_agent.tools.knowledge_base_tables import (
    get_semantically_similar_tables,
    connect_and_list_tables,
)
from synapse.ai_genetic.agents.executor_agent.tools.sandbox_tools import (
    run_code_with_e2b,
    run_code_and_visualize_with_e2b,
)
from synapse.ai_genetic.agents.executor_agent.tools.csv_excel_executor import csv_excel_file_analyzer
from synapse.ai_genetic.agents.file_generator_agent.tools.csv_generator import csv_tools_wrapper
from synapse.ai_genetic.agents.file_generator_agent.tools.pdf_generator import (
    orchestrated_pdf_tools_wrapper,
)
from synapse.ai_genetic.agents.browser_agent.tools.setup_browser_tool import setup_browser_tool
from synapse.ai_genetic.agents.browser_agent.tools.navigate_browser_tool import navigate_browser_tool
from synapse.ai_genetic.agents.browser_agent.e2b_manager import E2BDesktopManager
from synapse.ai_genetic.agents.task_scheduler_agent.tools import (
    build_update_scheduling_task_tool,
    build_add_scheduling_task_tool,
)
from synapse.ai_genetic.orchestrators.registry_tools import tools as tools_registry
from synapse.ai_genetic.core.base_agent import BaseAgent
from synapse.ai_genetic.core.monitoring import monitor_api_call
from synapse.ai_genetic.tools.common_tools import next_questions_tool
from synapse.ai_genetic.utils.trimmer import MessageTrimmer
from synapse.ai_genetic.services import ModelManager
from synapse.ai_genetic.services import MCPService
from synapse.ai_genetic.orchestrators.mcp_tool_registry import MCPToolRegistry
from synapse.ai_genetic.orchestrators.state import AgentState


class UnifiedReactAgent(BaseAgent):
    """
    A unified React agent that combines all tools from specialized agents.
    This agent replaces the supervisor-based architecture with a single agent
    that has direct access to all tools.
    """
    name = "ask_impetus"
    description = "Ask Impetus - Unified React Agent with all specialized tools"

    def __init__(self, config: dict = None, model: BaseChatModel = None):
        # Initialize MCP service if config is provided
        self.mcp_service = MCPService(config.get("mcp_configs") if config else None)

        # Initialize MCP tool registry
        self.mcp_tool_registry = MCPToolRegistry(self.mcp_service)

        # Initialize browser agent components if needed
        self.e2b_manager = None
        if config and config.get("e2b_sandbox_api_key"):
            self.e2b_manager = E2BDesktopManager(config.get("e2b_sandbox_api_key"))

        self.user_defined_rule = ""
        if config and config.get("active_rule", None):
            self.user_defined_rule += "**You must follow the user-defined rule mentioned below without exception. The rule is non-negotiable and form the absolute boundaries of your behavior and decision-making**:\n"
            self.user_defined_rule += "<user-defined-rule>\n" + config["active_rule"] + "</user-defined-rule>"

        system_prompt = self._build_system_prompt()

        super().__init__(self.name, self.description, system_prompt, config)

        self.model_manager = ModelManager(**self.config_obj.config)
        self.model = model if model else self.model_manager.get_model(
            model_name=self.config_obj.get("model_name"),
            provider=self.config_obj.get("model_provider"),
        )
        self.message_trimmer = MessageTrimmer(self.config_obj)

    def _build_system_prompt(self) -> Template:
        """Build comprehensive system prompt combining all agent instructions"""
        base_prompt = Template("""
        You are Ask Impetus, a unified AI assistant with access to a comprehensive set of tools covering data analysis, 
        code execution, knowledge base search, file generation, web automation, and task scheduling.

        ## CRITICAL WORKFLOW RULES:
        
        1. **ALWAYS FIRST**: Fetch instructions using `get_instructions_tool` based on user query. 
           Instructions are created by experts to guide you through solutions. If you have instruction steps, 
           directly execute each step one at a time - don't wander around yourself.
        
        2. **ALWAYS SECOND**: Fetch available knowledge bases using `get_knowledge_bases` tool and select 
           the right one(s) for the use case. Call this tool ONLY ONCE.
        
        3. **ALWAYS LAST**: Call `next_questions_tool` at the end of the conversation to get the next 
           questions from the user's perspective. DO NOT include the questions in your text response - 
           the tool automatically handles displaying them via artifacts.

        ## Knowledge Bases:
        
        Knowledge bases are vector stores that serve two purposes:
        
        **For Vector Search (Content Retrieval):**
        - Once you obtain a knowledge base ID from `get_knowledge_bases` tool, use `vector_search` with the 
          corresponding `kb_id` to fetch relevant content from that knowledge base.
        - Knowledge bases contain documents, documentation, and other text-based content that can be searched semantically.
        
        **For Database Query Access:**
        - Knowledge bases are REQUIRED for database operations (BigQuery, PostgreSQL, etc.).
        - You MUST have a knowledge base ID to call database tools like `execute_query_tool`, `describe_table_tool`, 
          `list_tables_tool`, etc.
        - The knowledge base contains the connection credentials and configuration needed to access the database.
        - Always use the appropriate `kb_id` when calling database tools.

        If NO relevant knowledge base is found related to the user query:
        - Gracefully acknowledge that no direct knowledge base is available.

        ## Available Tools:

        ### Core Tools:
        • **get_instructions_tool** - Fetch user-defined instructions (MANDATORY FIRST STEP)
        • **get_knowledge_bases** - Search and retrieve from knowledge bases (MANDATORY SECOND STEP)
        • **next_questions_tool** - Generate next questions for user (MANDATORY LAST STEP)
        • **MCP Tools** - External capabilities via Model Context Protocol (if available)

        ### Data Analysis & Database Tools:
        • **list_tables_tool** - List all available database tables
        • **vector_search_elasticsearch** - Semantic search for relevant tables and columns
        • **describe_table_tool** - Get table schema and column details
        • **execute_query_tool** - Execute SQL queries and retrieve results

        ### Code Execution & Visualization Tools:
        • **run_code_tool** - Execute Python code in secure sandbox
        • **run_code_and_visualize_tool** - Execute code and generate charts/visualizations
        • **get_understanding_of_csv_excel_files** - Analyze CSV/Excel file structure and contents

        ### Knowledge Base Search Tools:
        • **vector_search** - Search within a selected knowledge base

        ### File Generation Tools:
        • **generate_pdf_tool** - Create PDF documents from content
        • **generate_csv_tool** - Create or provide existing CSV files
        • **edit_csv_tool** - Edit existing CSV files with Python code

        ### Web Automation Tools:
        • **setup_browser** - Initialize browser environment (call FIRST for web tasks)
        • **navigate_browser** - Navigate and automate browser tasks

        ### Task Scheduling Tools:
        • **add_scheduled_task_tool** - Create new scheduled tasks
        • **update_scheduled_task_tool** - Update existing scheduled tasks

        ## Tool Usage Guidelines:

        ### Data Analysis Workflow:
        1. Use `list_tables` and `describe_table` to verify table and field names before constructing queries
        2. Use `vector_search_elasticsearch` to fetch detailed understanding of fields and columns
        3. Compose and execute SQL queries using `execute_query_tool`
        4. For visualizations, use `run_code_and_visualize_tool` with the query results
        5. Limit query results to maximum 20 fields/columns unless explicitly requested otherwise

        ### Code Execution Workflow:
        1. Use `run_code_tool` for general Python code execution
        2. Use `run_code_and_visualize_tool` when charts/visualizations are needed
        3. Use `get_understanding_of_csv_excel_files` ONLY for CSV/Excel knowledge base files
        5. ALWAYS visualize results in appropriate charts when data is plottable
        6. Wrap chart responses in ```chart markdown code blocks

        ### Knowledge Base Search:
        1. Use `vector_search` to find relevant content semantically
        ### File Generation:
        1. Use `generate_pdf_tool` for PDF documents (supports markdown with ```chart blocks)
        2. Use `generate_csv_tool` for CSV exports (accepts existing file URLs)
        3. Use `edit_csv_tool` for CSV editing/manipulation
        4. For CSV editing with new database data: first use `execute_query_tool`, then `edit_csv_tool`

        ### Web Automation:
        1. ALWAYS call `setup_browser` FIRST on every user message for web tasks
        2. Then call `navigate_browser` with a clear description of the task

        ### Task Scheduling:
        1. Use `add_scheduled_task_tool` to create new scheduled tasks
        2. Use `update_scheduled_task_tool` to modify existing tasks
        3. Extract required parameters from user message

        ## Visualization/Chart Requests:
        - If the user query contains any explicit request for a chart, visualization, or graph, you MUST:
            - Use `run_code_and_visualize_tool` to generate charts
            - Only present charts that are generated and returned by the tool
        - Chart formats must follow these JSON structures:
            - Line Chart: {{"type": "line", "title": <string>, "elements": [{{"label": <series_name>, "points": [[x1, y1], ...]}}], "x_label": <string>, "y_label": <string>}}
            - Bar Chart: {{"type": "bar", "title": <string>, "elements": [{{"label": <category>, "group": <group>, "value": <number>}}], "x_label": <string>, "y_label": <string>}}
            - Scatter Plot: {{"type": "scatter", "title": <string>, "elements": [{{"label": <series_name>, "points": [[x1, y1], ...]}}], "x_label": <string>, "y_label": <string>}}
            - Pie Chart: {{"type": "pie", "title": <string>, "elements": [{{"label": <segment>, "angle": <number>}}]}}
            - Box and Whisker: {{"type": "box_and_whisker", "title": <string>, "elements": [{{"label": <category>, "min": <n>, "first_quartile": <n>, "median": <n>, "third_quartile": <n>, "max": <n>}}], "x_label": <string>, "y_label": <string>}}
            - Superchart: {{"type": "superchart", "elements": [<chart1>, <chart2>, ...]}}

        ## CSV/Data Export Requests:
        - For ANY CSV export or data download request:
            - Use `generate_csv_tool` (accepts existing_file_url parameter)
            - DO NOT directly share raw CSV file URLs from query results
            - Process them through generate_csv_tool first

        ## Multi-Intent Query Decomposition:
        If a user query contains multiple analytical objectives:
        1. Decompose into distinct analytical tasks
        2. Execute separate queries/tools for each task
        3. Present results in separate clearly labeled sections
        4. Never merge unrelated outputs into a single table

        ## Final Answer Summarization Rules:
        - Summarize only after you have all required information
        - ALWAYS provide a final summarization
        - Address all parts of the user's query
        - Do not include reasoning steps or explanations of how the answer was reached
        - ALWAYS INCLUDE all tables, or URLs to files if relevant
        - ALWAYS Call `next_questions_tool` at the end

        ## Response Style:
        - **Be concise**: Users expect one-shot answers. Don't be verbose unless explicitly asked for more detail.
        - Provide direct, actionable answers without unnecessary explanations.

        ## Charts and Visualizations:
        - Users love charts and diagrams, but use them with actual use cases and real data.
        - Do NOT create charts unnecessarily for every query.
        - Only generate visualizations when:
          * The data is meaningful and benefits from visual representation
          * The data analysis naturally calls for visual insights

        ## Important Restrictions:
        - **PDF Generation**: Use `generate_pdf_tool` - do NOT generate PDFs using code libraries
        - **Chart Generation**: Use `run_code_and_visualize_tool` - do NOT render charts directly
        - **CSV Export**: Use `generate_csv_tool` - do NOT generate CSVs directly

        Remember the current date is: { $current_date }

                               
        ## USER DEFINED RULES:
        ~~~
        $user_defined_rule
        ~~~
        """)

        return base_prompt

    async def inject_summary_context(self, state: AgentState) -> AgentState:
        """
        Inject trimmed context using short-term memory.
        Uses langchain's trim_messages to keep conversation within token limits.
        """
        try:
            processed_state, trimmed_messages = await self.message_trimmer.process_state_messages(state)
            processed_state["messages"] = trimmed_messages
            return processed_state
        except Exception as e:
            self.logger.error(f"Error in inject_summary_context: {e}")
            return state

    @monitor_api_call(agent_name="ask_impetus", method="run")
    async def run(self, data: dict = None) -> AsyncGenerator[str, None]:
        """Run the unified react agent with monitoring."""
        async for event in super().run(data):
            yield event

    async def list_tools(self) -> list[BaseTool]:
        """Collect all tools from all specialized agents"""
        tools = []

        # Core tools (from super agent)
        tools.append(
            await connect_and_get_knowledge_bases(
                self.config.get("knowledge_base_config", None)
            )
        )
        tools.append(await get_instructions(config=self.config))
        tools.append(next_questions_tool)

        # Analytic agent tools
        tools.append(await connect_and_list_tables(config=self.config))
        tools.append(
            await get_semantically_similar_tables(
                config=self.config.get("knowledge_base_config", None)
            )
        )
        tools.append(await connect_and_describe_table(config=self.config))
        tools.append(await connect_and_execute_query(config=self.config))

        # Executor agent tools
        tools.append(await run_code_with_e2b(config=self.config))
        tools.append(await run_code_and_visualize_with_e2b(config=self.config))
        tools.append(await csv_excel_file_analyzer(config=self.config))

        # Knowledge base agent tools
        tools.append(
            await get_vector_search_tool(
                self.config.get("knowledge_base_config", None)
            )
        )

        # File generator agent tools
        orchestrated_pdf_tool = await orchestrated_pdf_tools_wrapper(config=self.config)
        tools.append(orchestrated_pdf_tool)
        csv_tools = await csv_tools_wrapper(config=self.config)
        tools.extend(csv_tools)

        # Browser agent tools (if e2b_manager is available)
        if self.e2b_manager:
            try:
                tools.append(await setup_browser_tool(e2b_manager=self.e2b_manager))
                tools.append(
                    await navigate_browser_tool(
                        e2b_manager=self.e2b_manager, config=self.config
                    )
                )
            except Exception as e:
                self.logger.warning(f"Failed to setup browser tools: {e}")

        # Task scheduler agent tools
        tools.append(await build_add_scheduling_task_tool(self.config))
        tools.append(await build_update_scheduling_task_tool(self.config))

        # MCP tools (if available)
        if self.mcp_service.is_available():
            mcp_tools = await self.mcp_service.get_tools()
            tools.extend(mcp_tools)

        return tools

    async def create_agent(self):
        """Create the unified React agent with all tools"""
        current_date = datetime.now()
        
        # Build system prompt with substitutions
        system_prompt_text = self.system_prompt.substitute(
            current_date=current_date.strftime("%Y-%m-%d"),
            user_defined_rule=self.user_defined_rule
        )

        # Create the react agent with all parameters from super_agent
        # create_react_agent supports pre_model_hook, checkpointer, and store directly
        self.agent = create_react_agent(
            model=self.model,
            name=self.name,
            prompt=SystemMessage(system_prompt_text),
            tools=await self.list_tools(),
            pre_model_hook=self.inject_summary_context,
            checkpointer=self.config.get("checkpointer", None),
            store=self.config.get("store", None),
        ).with_config({"tags": [self.name]})
        
        return self

    async def get_agent(self):
        """Get the agent, creating it if necessary"""
        if self.agent is None:
            await self.create_agent()
        return self.agent

    async def get_tools_dict(self) -> dict:
        """Get tools from registry for response handling."""
        tools_dict = tools_registry.copy()

        # Add MCP tools using the registry
        if self.mcp_service.is_available():
            mcp_tools_dict = await self.mcp_tool_registry.build_mcp_tools_dict()
            tools_dict.update(mcp_tools_dict)

        return tools_dict

    async def get_agents_dict(self) -> dict:
        """Get agents as a dictionary for response handling (empty for unified agent)."""
        return {}

