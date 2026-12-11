# IFC coordination and site-model verification

Use for ordinary civilian BIM/site layout and MEP routing deliverables. Respect the task's specified IFC version, library version, classes, property sets, spatial containment, units and output entry point. Do not infer compliance from a visually plausible model.

## 1. Drawing extraction

Read the actual drawing images, including notes, schedules, sections and revisions. Build a numerical drawing-derived geometry ledger (dimensions, origins, elevations, envelope sizes, facing, clearances, entries and row endpoints). Reconcile grid, tile, structural and circulation offsets explicitly. Note drawing-reading uncertainty rather than silently snapping conflicting geometry.

For prose site briefs, extract literal governing requirements and cross-references before placement. Treat supplied coordinates as authoritative. Preserve inputs.

## 2. Geometry and routing

Construct fixed background and geometry first, then place or route services. Check phase/interface requirements and all required service endpoints. Use a simple analytical checker before export: footprint exclusions and setbacks, point/segment distances, row-length coverage, connectivity via segment endpoint/intersection graph, stipulated separation axes, clearance and actual solid bounds including insulation.

Avoid coincident or overlapping solid elbows; split junctions or use a nonoverlapping representation while preserving the connected centerline graph. Do not claim a bounding-box overlap is a true solid clash when a notched/extruded shape has a void there.

Infer route axes from the actual extrusion direction or known transverse section, not simply the longest overall bounding-box dimension: a short entry stub may be shorter than its width. Distinguish envelope contact/nominal centerline connectivity from fabrication fitting or hydraulic continuity.

## 3. Candidate construction

Produce an entire parseable candidate early. Then optimize length/cost only subject to retained feasibility. Keep deterministic drawing-derived literals in a self-contained builder when the task prohibits reading drawings at runtime.

Respect the library's placement-unit convention independently of project geometry units; for IfcOpenShell API placement matrices are commonly given in metres even with millimetre project units (verify the chosen API). Avoid unsupported 3D profile points in 2D profiles.

## 4. Export and independent validation

Execute the actual builder in its specified environment. Reopen the emitted file using `ifcopenshell.open(path)`. Run `ifcopenshell.validate.validate(model, logger, express_rules=True)` using a `json_logger` and inspect findings.

Tessellate actual solids via `ifcopenshell.geom.create_shape` where appropriate and verify dimensions, placements, counts, rotations, property sets and network payload from the exported IFC, not merely pre-export parameters. Retain the returned shape object while accessing its `.geometry` buffers (including face indices and vertices). Accessing geometry from a temporary shape can leave dangling native buffers.

For shaped products, supply a valid local placement even when identity. Full EXPRESS validation checks `IfcProduct.PlacementForShapeRepresentation`. Check actual solid intersections for ambiguous bounding-box clashes. Compare against an independently implemented analytical audit; include worst-case achieved values with their binding thresholds and units.

Run the builder twice to distinct temporary outputs, compare bytes/hashes when determinism is required, and record real wall clock. Keep validation reports and temporary files outside final submission unless the task calls for them. For a staggered sprinkler grid, assign shifted heads to their nominal grid row when assessing neighbour spacing. Grouping by exact Y can create spurious missing-head gaps.

Independently compute protection-cell areas by clipping nearest-head (Voronoi) halfplanes to the actual room footprint, and check their summed area closes to the room area. Treat this as geometric screening, not hydraulic validation or a full fire-code determination.

## 5. Branched routes and negative controls

For branched coordination routes, independently derive both a physical contact graph from actual tessellated solid envelopes/interfaces and a nominal centerline graph from the IFC Axis representations. A nominal tee branch may extend its logical axis to the trunk centre while its solid ends flush at the tee face. Explicitly distinguish logical and physical extents and length conventions.

For round insulated pipes, a conservative short jacket collar can represent the tee interface without overlapping separate segment solids. Document that this is a coordination envelope rather than fabricated flow geometry. A conservative AABB checker can establish absence of hard clashes when it finds no overlapping boxes, but apparent overlapping boxes require actual-solid inspection.

Include a copied-IFC negative control such as moving one element atop another and a branch away from its trunk. Check that clash, drawing reconciliation and connectivity gates detect the faults. Convert NumPy boolean scalars to Python bool before emitting manual coverage statuses. `np.bool_(True) is True` is false and can spuriously mark successful checks unresolved.

## 6. Delivery and limitations

Deliver exactly the specified files. Include a drawing-note reconciliation sidecar if requested or allowed. Document geometry assumptions, any outstanding violations and what the audit does not establish (e.g. hydraulic/structural sizing, fabrication, commissioning, professional approval, unavailable external grading). Do not claim global optimality or real-world compliance based only on a local feasibility audit.
