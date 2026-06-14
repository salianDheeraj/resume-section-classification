#!/usr/bin/env python3
"""
Simpler debug script: directly test ContainmentRuntimeContext with mock spans.
"""

import sys
import os
import logging
from typing import List
from uuid import uuid4

# Configure logging to show all debug messages
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s | %(name)s | %(levelname)s | %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('/tmp/runtime_context_debug.log', mode='w')
    ]
)

logger = logging.getLogger(__name__)

def test_containment_runtime():
    """Test ContainmentRuntimeContext with simple mock spans."""
    
    logger.info(f"\n{'='*80}")
    logger.info(f"Testing ContainmentRuntimeContext with mock spans")
    logger.info(f"{'='*80}")
    
    try:
        # Import required classes
        from backend.semantic.models.evidence import EvidenceSpan
        from backend.models.entities import BoundingBox
        from backend.semantic.containment.containment_runtime import ContainmentRuntimeContext
        
        # Create minimal mock spans
        logger.debug("Creating mock spans...")
        spans = []
        for i in range(5):
            span = EvidenceSpan(
                id=uuid4(),
                text=f"Test span {i}",
                page=0,
                bbox=BoundingBox(x0=10+i*50, y0=10, x1=60+i*50, y1=30),
                reading_order_index=i,
            )
            spans.append(span)
        
        logger.info(f"Created {len(spans)} mock spans")
        logger.info(f"Span IDs: {[str(s.id)[:8] for s in spans]}")
        
        # Now try to create ContainmentRuntimeContext
        logger.debug(f"Creating ContainmentRuntimeContext...")
        context = ContainmentRuntimeContext(spans)
        
        logger.info(f"✅ SUCCESS: ContainmentRuntimeContext created")
        logger.info(f"   - Profiles: {len(context.profiles)} pages")
        logger.info(f"   - Clusters: {len(context.clusters)} pages")
        logger.info(f"   - Localized valleys: {len(context.localized_valleys)} pages")
        logger.info(f"   - Graphics: {len(context.containment_graphics)} items")
        
        return True
        
    except Exception as e:
        error_msg = f"{type(e).__name__}: {e}"
        logger.error(f"❌ ERROR: {error_msg}", exc_info=True)
        return False

def main():
    print("\n" + "="*80)
    print("MOCK DATA CONTAINMENT RUNTIME DEBUG TOOL")
    print("="*80 + "\n")
    
    success = test_containment_runtime()
    
    # Summary
    print("\n" + "="*80)
    print("SUMMARY")
    print("="*80)
    if success:
        print("✅ ContainmentRuntimeContext initialized successfully with mock data")
    else:
        print("❌ ContainmentRuntimeContext failed with mock data")
    
    print(f"\nDetailed logs written to: /tmp/runtime_context_debug.log")
    print("="*80 + "\n")

if __name__ == "__main__":
    main()
