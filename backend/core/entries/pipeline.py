from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from backend.core.entries.roles import assemble_role_candidates
from backend.core.entries.assembly import EntryAssemblyEngine
from backend.core.entries.models import RoleCandidate, SemanticEntryCandidate

if TYPE_CHECKING:
    from backend.models.entities import Block

LOGGER = logging.getLogger(__name__)


class EntryPipeline:
    """
    Entry-level structural assembly pipeline.
    
    Orchestrates the entire entry reconstruction flow:
    1. Role Candidate Detection (roles.py)
    2. Boundary Extension & Residual Pass (assembly.py)
    """

    def __init__(self):
        pass

    def run(self, blocks: list[Block]) -> tuple[list[RoleCandidate], list[SemanticEntryCandidate]]:
        """
        Run the entry assembly pipeline.
        
        Args:
            blocks: List of normalized document blocks
            
        Returns:
            A tuple of (role_candidates, assembled_entries)
        """
        LOGGER.info(f"Running EntryPipeline on {len(blocks)} blocks.")
        
        # 1. Role Candidate Detection
        role_candidates = assemble_role_candidates(blocks)
        LOGGER.info(f"Detected {len(role_candidates)} role candidates.")
        
        # 2. Entry Boundary Detection & Reconstruction
        engine = EntryAssemblyEngine(blocks, role_candidates)
        entries = engine.assemble()
        LOGGER.info(f"Assembled {len(entries)} entry candidates.")
        
        # 3. Local Structural Coherence (Interior Reconstruction)
        from backend.core.entries.interior import assemble_entry_interior
        
        # Group role candidates by block index for fast lookup
        roles_by_block: dict[int, list[RoleCandidate]] = {}
        # Since block_id is formatted as block_index, let's extract the index safely
        # or associate roles based on matching block_id. Let's build a map from block_id to index.
        block_id_to_index = {block.block_id: idx for idx, block in enumerate(blocks)}
        
        for role in role_candidates:
            if role.block_id in block_id_to_index:
                idx = block_id_to_index[role.block_id]
                if idx not in roles_by_block:
                    roles_by_block[idx] = []
                roles_by_block[idx].append(role)
                
        for entry in entries:
            assemble_entry_interior(entry, blocks, roles_by_block)
            
        LOGGER.info("Completed interior reconstruction pass on entries.")
        
        return role_candidates, entries
