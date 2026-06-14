// Simulation of Flow A (Predefined) and Flow B (Resume Heading)
// from app/labeling/page.tsx to trace the state and identify bugs.

const mockBlocks = [
  { block_id: "block_1", text: "SUMMARY", page_index: 0, x0: 10, y0: 10, x1: 100, y1: 20 },
  { block_id: "block_2", text: "Highly motivated software developer...", page_index: 0, x0: 10, y0: 25, x1: 200, y1: 50 },
  { block_id: "block_3', text: 'Skills: React, Python...", page_index: 0, x0: 10, y0: 55, x1: 200, y1: 80 }
];

function simulate() {
  console.log("=== START SIMULATION ===");

  // Helper to get section style/color (similar to getSectionStyle in page.tsx)
  const getSectionStyle = (sectionType) => {
    if (!sectionType) return "dashed";
    const upper = sectionType.toUpperCase();
    if (upper.includes("EDUCATION")) return "purple";
    if (upper.includes("EXPERIENCE")) return "emerald";
    if (upper.includes("SKILLS")) return "blue";
    if (upper.includes("PERSONAL")) return "pink";
    return "amber";
  };

  // --- FLOW A: Choose Predefined Heading ("EDUCATION") ---
  console.log("\n--- FLOW A: PREDEFINED HEADING FLOW ---");
  let labelsA = {};
  
  // 1. Draw Box
  let sectionPopupA = {
    x: 150,
    y: 200,
    blockIds: ["block_1", "block_2"],
    boxCoords: { x0: 5, y0: 5, x1: 210, y1: 60 },
    pageIndex: 0
  };
  let selectedHeadingBlockIdA = null;

  console.log("Before Save:");
  console.log("sectionPopup:", sectionPopupA);
  console.log("selectedHeadingBlockId:", selectedHeadingBlockIdA);
  console.log("boxCoords:", sectionPopupA.boxCoords);
  console.log("labels:", labelsA);

  // 2. Select Predefined Option ("EDUCATION")
  let sectionTypeA = "EDUCATION";
  let sectionBoxIdA = sectionTypeA && sectionPopupA.boxCoords
    ? `box_A_12345`
    : null;

  console.log("Generated sectionBoxId:", sectionBoxIdA);

  // 3. Save (Updates generation)
  let updatesA = sectionPopupA.blockIds.map((bid) => {
    const existing = labelsA[bid] || { metadata: {} };
    const metadata = { ...existing.metadata };
    if (sectionBoxIdA && sectionPopupA.boxCoords) {
      metadata.section_box_id = sectionBoxIdA;
      metadata.box_x0 = sectionPopupA.boxCoords.x0;
      metadata.box_y0 = sectionPopupA.boxCoords.y0;
      metadata.box_x1 = sectionPopupA.boxCoords.x1;
      metadata.box_y1 = sectionPopupA.boxCoords.y1;
    }

    let role = null;
    if (sectionTypeA) {
      if (selectedHeadingBlockIdA) {
        role = bid === selectedHeadingBlockIdA ? "HEADING" : null;
        metadata.heading_source = "content";
      } else {
        role = null;
        const predefinedTypes = ["EDUCATION", "EXPERIENCE", "SKILLS", "PERSONAL_DETAILS", "MISCELLANEOUS"];
        metadata.heading_source = predefinedTypes.includes(sectionTypeA) ? "predefined" : "custom";
      }
    }
    return {
      block_id: bid,
      section_type: sectionTypeA,
      role,
      parent_id: null,
      metadata
    };
  });

  // Apply updates to labels
  updatesA.forEach((u) => {
    labelsA[u.block_id] = {
      section_type: u.section_type,
      role: u.role,
      parent_id: u.parent_id,
      metadata: u.metadata
    };
  });

  console.log("\nAfter Save:");
  console.log("labels:", JSON.stringify(labelsA, null, 2));

  // Compute sectionBoxes
  let sectionBoxesA = [];
  const boxesMapA = new Map();
  mockBlocks.forEach((block) => {
    const label = labelsA[block.block_id];
    if (label && label.section_type && label.metadata && label.metadata.section_box_id) {
      const boxId = label.metadata.section_box_id;
      if (!boxesMapA.has(boxId)) {
        boxesMapA.set(boxId, {
          section_type: label.section_type,
          x0: Number(label.metadata.box_x0),
          y0: Number(label.metadata.box_y0),
          x1: Number(label.metadata.box_x1),
          y1: Number(label.metadata.box_y1),
        });
      }
    }
  });
  sectionBoxesA = Array.from(boxesMapA.entries());
  console.log("sectionBoxes:", sectionBoxesA);
  console.log("Style resolved for box:", getSectionStyle(sectionBoxesA[0]?.[1]?.section_type));


  // --- FLOW B: Click Resume Heading ("SUMMARY") ---
  console.log("\n\n--- FLOW B: RESUME HEADING FLOW ---");
  let labelsB = {};
  
  // 1. Draw Box
  let sectionPopupB = {
    x: 150,
    y: 200,
    blockIds: ["block_1", "block_2"],
    boxCoords: { x0: 5, y0: 5, x1: 210, y1: 60 },
    pageIndex: 0
  };

  // 2. Click Heading Text Inside Box (block_1)
  let selectedHeadingBlockIdB = "block_1";

  console.log("Before Save:");
  console.log("sectionPopup:", sectionPopupB);
  console.log("selectedHeadingBlockId:", selectedHeadingBlockIdB);
  console.log("boxCoords:", sectionPopupB.boxCoords);
  console.log("labels:", labelsB);

  // 3. Save as Section Heading
  let headingBlock = mockBlocks.find(b => b.block_id === selectedHeadingBlockIdB);
  let sectionTypeB = headingBlock.text.trim(); // "SUMMARY"
  let sectionBoxIdB = sectionTypeB && sectionPopupB.boxCoords
    ? `box_B_54321`
    : null;

  console.log("Generated sectionBoxId:", sectionBoxIdB);

  // Updates generation
  let updatesB = sectionPopupB.blockIds.map((bid) => {
    const existing = labelsB[bid] || { metadata: {} };
    const metadata = { ...existing.metadata };
    if (sectionBoxIdB && sectionPopupB.boxCoords) {
      metadata.section_box_id = sectionBoxIdB;
      metadata.box_x0 = sectionPopupB.boxCoords.x0;
      metadata.box_y0 = sectionPopupB.boxCoords.y0;
      metadata.box_x1 = sectionPopupB.boxCoords.x1;
      metadata.box_y1 = sectionPopupB.boxCoords.y1;
    }

    let role = null;
    if (sectionTypeB) {
      if (selectedHeadingBlockIdB) {
        role = bid === selectedHeadingBlockIdB ? "HEADING" : null;
        metadata.heading_source = "content";
      } else {
        role = null;
        const predefinedTypes = ["EDUCATION", "EXPERIENCE", "SKILLS", "PERSONAL_DETAILS", "MISCELLANEOUS"];
        metadata.heading_source = predefinedTypes.includes(sectionTypeB) ? "predefined" : "custom";
      }
    }
    return {
      block_id: bid,
      section_type: sectionTypeB,
      role,
      parent_id: null,
      metadata
    };
  });

  // Apply updates to labels
  updatesB.forEach((u) => {
    labelsB[u.block_id] = {
      section_type: u.section_type,
      role: u.role,
      parent_id: u.parent_id,
      metadata: u.metadata
    };
  });

  console.log("\nAfter Save:");
  console.log("labels:", JSON.stringify(labelsB, null, 2));

  // Compute sectionBoxes
  let sectionBoxesB = [];
  const boxesMapB = new Map();
  mockBlocks.forEach((block) => {
    const label = labelsB[block.block_id];
    if (label && label.section_type && label.metadata && label.metadata.section_box_id) {
      const boxId = label.metadata.section_box_id;
      if (!boxesMapB.has(boxId)) {
        boxesMapB.set(boxId, {
          section_type: label.section_type,
          x0: Number(label.metadata.box_x0),
          y0: Number(label.metadata.box_y0),
          x1: Number(label.metadata.box_x1),
          y1: Number(label.metadata.box_y1),
        });
      }
    }
  });
  sectionBoxesB = Array.from(boxesMapB.entries());
  console.log("sectionBoxes:", sectionBoxesB);
  console.log("Style resolved for box:", getSectionStyle(sectionBoxesB[0]?.[1]?.section_type));
}

simulate();
