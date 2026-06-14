"""
Mutation registry — deterministic mutation-to-handler dispatch

Purpose:
- Explicit, deterministic mutation handling dispatch
- No dynamic discovery or plugin loading
- All handlers registered upfront
"""

from typing import Callable

from backend.semantic.workspace.mutations.base import MutationType, SemanticMutation
from backend.semantic.workspace.runtime.mutation_context import MutationContext


class MutationHandlerError(RuntimeError):
    """Raised when mutation handling fails"""

    pass


class MutationRegistry:
    """
    Deterministic mutation handler registry.
    
    Purpose:
    - Map MutationType → handler function
    - Explicit registration (no dynamic discovery)
    - Deterministic dispatch
    
    Properties:
    - No plugin loading
    - No reflection/introspection
    - All handlers registered upfront
    """

    def __init__(self):
        """Initialize empty registry"""
        self._handlers: dict[
            MutationType, Callable[[SemanticMutation, MutationContext], dict]
        ] = {}

    def register(
        self,
        mutation_type: MutationType,
        handler: Callable[[SemanticMutation, MutationContext], dict],
    ) -> None:
        """
        Register a handler for mutation type.
        
        Args:
            mutation_type: Type of mutation
            handler: Handler function (mutation, context) -> result dict
        
        Raises:
            ValueError: If already registered
        """
        if mutation_type in self._handlers:
            raise ValueError(f"Handler already registered for {mutation_type.value}")

        self._handlers[mutation_type] = handler

    def get_handler(self, mutation_type: MutationType) -> Callable:
        """
        Get handler for mutation type.
        
        Args:
            mutation_type: Type of mutation
        
        Returns:
            Handler function
        
        Raises:
            MutationHandlerError: If no handler registered
        """
        if mutation_type not in self._handlers:
            raise MutationHandlerError(
                f"No handler registered for mutation type: {mutation_type.value}"
            )

        return self._handlers[mutation_type]

    def is_registered(self, mutation_type: MutationType) -> bool:
        """
        Check if handler registered for mutation type.
        
        Args:
            mutation_type: Type to check
        
        Returns:
            True if registered
        """
        return mutation_type in self._handlers

    def get_all_registered_types(self) -> list[MutationType]:
        """
        Get all registered mutation types.
        
        Returns:
            Sorted list of registered types
        """
        return sorted(self._handlers.keys(), key=lambda t: t.value)
