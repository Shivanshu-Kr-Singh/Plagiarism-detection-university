import React, { useCallback, useEffect, useRef } from 'react';
import { drag as d3drag } from 'd3-drag';
import { forceCollide, forceLink, forceManyBody, forceSimulation, forceX, forceY } from 'd3-force';
import { select } from 'd3-selection';
import { zoom as d3zoom, zoomIdentity } from 'd3-zoom';
import 'd3-transition';

const DEFAULT_WIDTH = 900;
const MIN_ZOOM = 0.15;
const MAX_ZOOM = 8;
const LABEL_MIN_ZOOM = 0.85;

const edgeKey = (e) => `${e.source}-${e.target}`;

/**
 * Interactive, Neo4j-style force graph.
 *
 *  - scroll to zoom, drag the background to pan
 *  - drag a node to move it (it stays pinned; double-click it to release)
 *  - hover a node to light up its neighbourhood and dim everything else
 *  - click a node or a link to select it (reported through the callbacks)
 *
 * The simulation runs live and is drawn with d3 directly (no React re-render per frame).
 * Positions are kept between data changes, so moving the similarity slider morphs the graph
 * instead of rebuilding it.
 *
 * Props: nodes [{id, ...}], edges [{source, target, weight, color}], colorOf(node), radiusOf(node),
 * labelOf(node), sourceIds (Set of probable-original node ids), selectedNodeId, selectedEdgeKey,
 * onNodeClick(node), onEdgeClick(edge), onBackgroundClick(), height (px).
 */
const ForceGraph = ({
  nodes,
  edges,
  colorOf,
  radiusOf,
  labelOf,
  sourceIds,
  selectedNodeId = null,
  selectedEdgeKey = null,
  onNodeClick,
  onEdgeClick,
  onBackgroundClick,
  height = 640,
}) => {
  const svgRef = useRef(null);
  const viewportRef = useRef(null);
  const zoomRef = useRef(null);
  const positionsRef = useRef(new Map());
  const zoomLevelRef = useRef(1);
  const hoverRef = useRef(null);
  const userZoomedRef = useRef(false); // true once the viewer zooms or pans by hand
  const highlightRef = useRef(() => {});
  const fitRef = useRef(() => {});
  const handlers = useRef({});
  const selection = useRef({});
  handlers.current = { colorOf, radiusOf, labelOf, onNodeClick, onEdgeClick, onBackgroundClick };
  selection.current = { selectedNodeId, selectedEdgeKey };

  useEffect(() => {
    const svg = select(svgRef.current);
    const viewport = select(viewportRef.current);
    viewport.selectAll('*').remove();

    const hadLayout = positionsRef.current.size > 0;
    const simNodes = nodes.map((n) => {
      const previous = positionsRef.current.get(n.id);
      return { ...n, x: previous?.x, y: previous?.y, fx: previous?.pinned ? previous.x : null, fy: previous?.pinned ? previous.y : null };
    });
    const simLinks = edges.map((e) => ({ ...e, key: edgeKey(e) }));
    const dense = simLinks.length > 200;
    const baseEdgeOpacity = dense ? 0.3 : 0.65;
    const linked = new Set(simLinks.flatMap((l) => [l.source, l.target]));
    const neighbours = new Map(simNodes.map((n) => [n.id, new Set()]));
    simLinks.forEach((l) => {
      neighbours.get(l.source)?.add(l.target);
      neighbours.get(l.target)?.add(l.source);
    });

    const edgeLayer = viewport.append('g');
    const visible = edgeLayer.selectAll('line.graph-edge').data(simLinks).join('line')
      .attr('class', 'graph-edge')
      .attr('stroke', (d) => d.color)
      .attr('stroke-width', (d) => 1 + 3 * d.weight)
      .attr('stroke-linecap', 'round')
      .style('pointer-events', 'none');
    const hit = edgeLayer.selectAll('line.graph-edge-hit').data(simLinks).join('line')
      .attr('class', 'graph-edge-hit')
      .attr('stroke', 'transparent')
      .attr('stroke-width', 9)
      .style('cursor', 'pointer')
      .on('click', (event, d) => {
        event.stopPropagation();
        handlers.current.onEdgeClick?.(edges.find((e) => edgeKey(e) === d.key));
      });
    hit.append('title').text((d) => `${labelOf(simNodes.find((n) => n.id === d.source) || { id: d.source })} ↔ ${labelOf(simNodes.find((n) => n.id === d.target) || { id: d.target })}: ${Math.round(d.weight * 100)}%`);

    const nodeLayer = viewport.append('g');
    const nodeSel = nodeLayer.selectAll('g.graph-node').data(simNodes, (d) => d.id).join('g')
      .attr('class', 'graph-node')
      .style('cursor', 'pointer');
    nodeSel.append('circle').attr('class', 'graph-ring')
      .attr('r', (d) => handlers.current.radiusOf(d) + 6)
      .attr('fill', 'none').attr('stroke-width', 2).attr('stroke-dasharray', '4 3')
      .attr('class', 'graph-ring stroke-gray-900 dark:stroke-white')
      .style('display', (d) => (sourceIds?.has(d.id) ? null : 'none'));
    nodeSel.append('circle').attr('class', 'graph-dot')
      .attr('r', (d) => handlers.current.radiusOf(d))
      .attr('fill', (d) => handlers.current.colorOf(d))
      .attr('stroke', '#ffffff').attr('stroke-width', 2);
    nodeSel.append('text').attr('class', 'graph-label fill-gray-700 dark:fill-gray-100')
      .attr('text-anchor', 'middle').attr('font-size', 11)
      .attr('y', (d) => handlers.current.radiusOf(d) + 14)
      .style('pointer-events', 'none')
      .text((d) => labelOf(d));
    nodeSel.append('title').text((d) => `${labelOf(d)} — double-click to release if pinned`);

    const simulation = forceSimulation(simNodes)
      .force('link', forceLink(simLinks).id((d) => d.id)
        .distance((l) => 50 + (1 - l.weight) * 160)
        .strength((l) => 0.02 + 0.22 * l.weight ** 2))
      .force('charge', forceManyBody().strength(-(dense ? 170 : 260)).distanceMax(500))
      .force('x', forceX(0).strength(0.04))
      .force('y', forceY(0).strength(0.04))
      .force('collide', forceCollide((d) => handlers.current.radiusOf(d) + 5))
      .alphaDecay(0.035);

    const render = () => {
      const place = (sel) => sel
        .attr('x1', (d) => d.source.x).attr('y1', (d) => d.source.y)
        .attr('x2', (d) => d.target.x).attr('y2', (d) => d.target.y);
      place(visible);
      place(hit);
      nodeSel.attr('transform', (d) => `translate(${d.x},${d.y})`);
      simNodes.forEach((n) => positionsRef.current.set(n.id, { x: n.x, y: n.y, pinned: n.fx != null }));
    };

    const applyHighlight = () => {
      const { selectedNodeId: pickedNode, selectedEdgeKey: pickedEdge } = selection.current;
      const focus = hoverRef.current ?? pickedNode;
      const near = focus != null ? neighbours.get(focus) : null;
      nodeSel.style('opacity', (d) => {
        if (focus == null) return linked.has(d.id) ? 1 : 0.5;
        return d.id === focus || near?.has(d.id) ? 1 : 0.12;
      });
      nodeSel.select('circle.graph-dot')
        .attr('stroke', (d) => (d.id === pickedNode ? '#111827' : '#ffffff'))
        .attr('stroke-width', (d) => (d.id === pickedNode ? 3.5 : 2));
      visible
        .attr('stroke-opacity', (d) => {
          if (d.key === pickedEdge) return 1;
          if (focus == null) return baseEdgeOpacity;
          return d.source.id === focus || d.target.id === focus ? 0.95 : 0.03;
        })
        .attr('stroke-width', (d) => (d.key === pickedEdge ? 2 + 4 * d.weight : 1 + 3 * d.weight));
      nodeSel.select('text').style('display', (d) => {
        const lit = d.id === focus || near?.has(d.id) || d.id === pickedNode;
        return zoomLevelRef.current >= LABEL_MIN_ZOOM || lit ? null : 'none';
      });
    };
    highlightRef.current = applyHighlight;

    nodeSel
      .on('mouseenter', (event, d) => { hoverRef.current = d.id; applyHighlight(); })
      .on('mouseleave', () => { hoverRef.current = null; applyHighlight(); })
      .on('click', (event, d) => {
        event.stopPropagation();
        handlers.current.onNodeClick?.(nodes.find((n) => n.id === d.id));
      })
      .on('dblclick', (event, d) => {
        event.stopPropagation();
        d.fx = null;
        d.fy = null;
        simulation.alpha(0.3).restart();
      })
      .call(d3drag()
        .on('start', (event, d) => {
          if (!event.active) simulation.alphaTarget(0.3).restart();
          d.fx = d.x;
          d.fy = d.y;
        })
        .on('drag', (event, d) => {
          d.fx = event.x;
          d.fy = event.y;
        })
        .on('end', (event) => {
          if (!event.active) simulation.alphaTarget(0);
        }));

    const size = () => ({ w: svgRef.current?.clientWidth || DEFAULT_WIDTH, h: svgRef.current?.clientHeight || height });

    const fit = (animate = true) => {
      const placed = simNodes.filter((n) => Number.isFinite(n.x));
      if (!placed.length) return;
      const pad = 60;
      const xs = placed.map((n) => n.x);
      const ys = placed.map((n) => n.y);
      const x0 = Math.min(...xs) - pad;
      const x1 = Math.max(...xs) + pad;
      const y0 = Math.min(...ys) - pad;
      const y1 = Math.max(...ys) + pad;
      userZoomedRef.current = false;
      const { w, h } = size();
      const k = Math.min(MAX_ZOOM / 2, Math.max(MIN_ZOOM, Math.min(w / (x1 - x0), h / (y1 - y0))));
      const transform = zoomIdentity.translate(w / 2 - (k * (x0 + x1)) / 2, h / 2 - (k * (y0 + y1)) / 2).scale(k);
      (animate ? svg.transition().duration(450) : svg).call(zoomRef.current.transform, transform);
    };
    fitRef.current = fit;

    const zoomBehaviour = d3zoom()
      .extent(() => { const { w, h } = size(); return [[0, 0], [w, h]]; })
      .scaleExtent([MIN_ZOOM, MAX_ZOOM])
      .on('zoom', (event) => {
        if (event.sourceEvent) userZoomedRef.current = true; // wheel, drag or pinch; not our own fit()
        viewport.attr('transform', event.transform);
        const before = zoomLevelRef.current >= LABEL_MIN_ZOOM;
        zoomLevelRef.current = event.transform.k;
        if (before !== (event.transform.k >= LABEL_MIN_ZOOM)) applyHighlight();
      });
    zoomRef.current = zoomBehaviour;
    svg.call(zoomBehaviour).on('dblclick.zoom', null);
    svg.on('click.background', (event) => {
      if (event.target === svgRef.current) handlers.current.onBackgroundClick?.();
    });

    if (!hadLayout) {
      // Settle most of the layout before the first paint, then centre it on the canvas.
      for (let i = 0; i < 160; i += 1) simulation.tick();
    }
    render();
    if (!hadLayout) fit(false);
    applyHighlight();

    simulation.on('tick', render);
    if (hadLayout) simulation.alpha(0.5).restart();
    else simulation.alpha(0.12).restart();

    // After the graph has morphed into its new shape, bring it back into view (unless the viewer has taken over).
    const refit = hadLayout ? setTimeout(() => { if (!userZoomedRef.current) fit(true); }, 1500) : null;

    return () => {
      clearTimeout(refit);
      simulation.stop();
      svg.on('.zoom', null).on('click.background', null);
      viewport.selectAll('*').remove();
    };
  }, [nodes, edges]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    highlightRef.current();
  }, [selectedNodeId, selectedEdgeKey]);

  const zoomBy = useCallback((factor) => {
    if (!zoomRef.current) return;
    select(svgRef.current).transition().duration(250).call(zoomRef.current.scaleBy, factor);
  }, []);

  const buttonClass = 'w-8 h-8 rounded-md bg-white/90 dark:bg-gray-800/90 border border-gray-300 dark:border-gray-600 text-gray-700 dark:text-gray-100 text-base font-bold hover:bg-gray-100 dark:hover:bg-gray-700';

  return (
    <div className="relative rounded-xl border border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-900/60 overflow-hidden" style={{ height }}>
      <svg ref={svgRef} role="img" aria-label="Submission similarity network" className="w-full h-full block touch-none" style={{ cursor: 'grab' }}>
        <g ref={viewportRef} data-testid="graph-viewport" />
      </svg>
      <div className="absolute top-3 right-3 flex flex-col gap-2">
        <button type="button" className={buttonClass} onClick={() => zoomBy(1.5)} aria-label="Zoom in" title="Zoom in">+</button>
        <button type="button" className={buttonClass} onClick={() => zoomBy(1 / 1.5)} aria-label="Zoom out" title="Zoom out">−</button>
        <button type="button" className={`${buttonClass} text-xs`} onClick={() => fitRef.current(true)} aria-label="Fit graph to view" title="Fit to view">Fit</button>
      </div>
      <p className="absolute bottom-2 left-3 text-[11px] text-gray-500 dark:text-gray-400 pointer-events-none">
        Scroll to zoom · drag the background to pan · drag a node to move it · double-click a node to release it
      </p>
    </div>
  );
};

export default ForceGraph;
