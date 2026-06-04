"""
Conversation Tree for Synapse Chat module.

Provides tree-based message threading and path finding.
"""

from typing import Any, Dict, List, Optional
from uuid import UUID


class TreeNode:
    """
    Represents a node in the conversation tree.

    Each node corresponds to a message and can have child messages
    representing branching conversations.
    """

    def __init__(self, message: Any):
        """
        Initialize TreeNode.

        Args:
            message: Message object or schema
        """
        self.message = message
        self.children: List["TreeNode"] = []

    @property
    def id(self) -> UUID:
        """Get the message ID."""
        if hasattr(self.message, 'id'):
            return self.message.id
        return self.message.get('id')

    @property
    def parent_id(self) -> Optional[UUID]:
        """Get the parent message ID."""
        if hasattr(self.message, 'parent_message_id'):
            return self.message.parent_message_id
        return self.message.get('parent_message_id')

    def add_child(self, child_node: "TreeNode") -> None:
        """Add a child node."""
        self.children.append(child_node)


class ConversationTree:
    """
    Manages conversation threading as a tree structure.

    Supports building trees from message lists, finding paths to specific
    messages, and extracting conversation contexts.
    """

    def __init__(self):
        """Initialize ConversationTree."""
        self.root: Optional[TreeNode] = None
        self.nodes: Dict[UUID, TreeNode] = {}
        self.conv_messages: List[Dict[str, Any]] = []
        self.current_conv_thread_id: Optional[UUID] = None

    def build_tree(self, messages: List[Any]) -> None:
        """
        Build a tree from a list of messages.

        Messages are connected via parent_message_id to form branches.

        Args:
            messages: List of message objects or schemas
        """
        self.nodes.clear()
        self.root = None

        for message in messages:
            msg_id = message.id if hasattr(message, 'id') else message.get('id')
            node = TreeNode(message)
            self.nodes[msg_id] = node

        for message in messages:
            msg_id = message.id if hasattr(message, 'id') else message.get('id')
            parent_id = (
                message.parent_message_id
                if hasattr(message, 'parent_message_id')
                else message.get('parent_message_id')
            )

            node = self.nodes[msg_id]

            if parent_id is None:
                if self.root is None:
                    self.root = node
            else:
                parent_node = self.nodes.get(parent_id)
                if parent_node:
                    parent_node.add_child(node)

    def find_path_to_node(self, target_id: UUID) -> List[TreeNode]:
        """
        Find the path from root to a specific node.

        Args:
            target_id: UUID of the target message

        Returns:
            List of TreeNodes from root to target
        """
        if not self.root:
            return []

        def dfs(node: TreeNode, path: List[TreeNode]) -> Optional[List[TreeNode]]:
            path.append(node)

            if node.id == target_id:
                return path.copy()

            for child in node.children:
                result = dfs(child, path)
                if result:
                    return result

            path.pop()
            return None

        return dfs(self.root, []) or []

    def process_conversation_message(self, path: List[TreeNode]) -> None:
        """
        Process a path of nodes into conversation messages.

        Args:
            path: List of TreeNodes representing the conversation path
        """
        self.conv_messages = []

        for node in path:
            message = node.message

            if hasattr(message, '__dict__'):
                msg_dict = {
                    "id": message.id if hasattr(message, 'id') else None,
                    "role": (
                        message.role.value
                        if hasattr(message.role, 'value')
                        else message.role
                    ) if hasattr(message, 'role') else None,
                    "content": message.content if hasattr(message, 'content') else None,
                    "parent_message_id": (
                        message.parent_message_id
                        if hasattr(message, 'parent_message_id')
                        else None
                    ),
                }
            else:
                msg_dict = {
                    "id": message.get('id'),
                    "role": message.get('role'),
                    "content": message.get('content'),
                    "parent_message_id": message.get('parent_message_id'),
                }

            self.conv_messages.append(msg_dict)

    def get_conversation_context(
        self,
        target_id: UUID,
        max_messages: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Get conversation context up to a specific message.

        Args:
            target_id: UUID of the target message
            max_messages: Maximum number of messages to include

        Returns:
            List of message dictionaries
        """
        path = self.find_path_to_node(target_id)
        self.process_conversation_message(path)

        if max_messages and len(self.conv_messages) > max_messages:
            return self.conv_messages[-max_messages:]

        return self.conv_messages

    def get_all_leaf_nodes(self) -> List[TreeNode]:
        """
        Get all leaf nodes (messages with no children).

        Returns:
            List of leaf TreeNodes
        """
        leaves = []

        for node in self.nodes.values():
            if not node.children:
                leaves.append(node)

        return leaves

    def get_branch_count(self, node_id: UUID) -> int:
        """
        Get the number of branches from a specific node.

        Args:
            node_id: UUID of the node

        Returns:
            Number of child branches
        """
        node = self.nodes.get(node_id)
        if node:
            return len(node.children)
        return 0

    def get_depth(self, node_id: UUID) -> int:
        """
        Get the depth of a node in the tree.

        Args:
            node_id: UUID of the node

        Returns:
            Depth from root (root = 0)
        """
        path = self.find_path_to_node(node_id)
        return len(path) - 1 if path else -1
