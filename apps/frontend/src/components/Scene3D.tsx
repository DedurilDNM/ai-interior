"use client";

import { Canvas } from '@react-three/fiber';
import { OrbitControls, PerspectiveCamera, Text, Environment, Lightformer } from '@react-three/drei';
import * as THREE from 'three';
import { useMemo } from "react";

// Рисовать ли стекло в оконных проёмах. Пока выключено по просьбе:
// нужны только проёмы (вырез + подоконник + перемычка), без синего стекла.
// Вернуть стекло = поставить true.
const SHOW_WINDOW_GLASS = false;

// Мебель пока выключена: фокус — стены, окна и дверные проёмы, расстановка
// мебели ещё не сделана. Вернуть мебель = поставить true.
const SHOW_FURNITURE = false;

const ROOM_FLOOR_COLORS: Record<string, string> = {
  living_room: "#E8E0F0",
  bedroom: "#E0E8F0",
  kitchen: "#F0E8D0",
  bathroom: "#D8F0E8",
  corridor: "#E8E8E8",
  balcony: "#F0E0E0",
  storage: "#E0E0E0",
};


// ─── Wall ────────────────────────────────────────────
function Wall({ wall }: { wall: any }) {
  const h = wall.height || 2.8;

  const geometry = useMemo(() => {
    if (!wall.polygon || wall.polygon.length < 3) return null;

    const shape = new THREE.Shape();

    wall.polygon.forEach((p: number[], index: number) => {
      const x = p[0];
      const z = -p[1];

      if (index === 0) shape.moveTo(x, z);
      else shape.lineTo(x, z);
    });

    if (Array.isArray(wall.holes)) {
      for (const hole of wall.holes) {
        if (!hole || hole.length < 3) continue;
        const path = new THREE.Path();
        hole.forEach((p: number[], index: number) => {
          const x = p[0];
          const z = -p[1];
          if (index === 0) path.moveTo(x, z);
          else path.lineTo(x, z);
        });
        shape.holes.push(path);
      }
    }

    return new THREE.ExtrudeGeometry(shape, {
      depth: h,
      bevelEnabled: false,
    });
  }, [wall, h]);

  if (!geometry) return null;

  return (
    <mesh geometry={geometry} rotation={[-Math.PI / 2, 0, 0]} castShadow receiveShadow>
      {/* roughness/metalness заданы осмысленно — без них IBL не проявляется
          и материал выглядит плоским «пластилином» */}
      <meshStandardMaterial color="#D1D5DB" roughness={0.92} metalness={0} />
    </mesh>
  );
}

// ─── Room Floor ──────────────────────────────────────
function RoomFloor({ room }: { room: any }) {
  const color = ROOM_FLOOR_COLORS[room.type] || '#F0F0F0';

  // Пол по настоящему контуру комнаты (свободное место между стенами). Раньше
  // это был прямоугольник по габариту — в Г-образных и скошенных комнатах он
  // вылезал под соседние стены и наружу.
  const geometry = useMemo(() => {
    if (!room.polygon || room.polygon.length < 3) return null;
    const shape = new THREE.Shape();
    room.polygon.forEach((p: number[], i: number) => {
      if (i === 0) shape.moveTo(p[0], -p[1]);
      else shape.lineTo(p[0], -p[1]);
    });
    return new THREE.ShapeGeometry(shape);
  }, [room.polygon]);

  if (geometry) {
    return (
      <mesh geometry={geometry} position={[0, 0.01, 0]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <meshStandardMaterial color={color} side={THREE.DoubleSide} roughness={0.6} metalness={0} />
      </mesh>
    );
  }
  return (
    <mesh
      position={[room.x + room.width / 2, 0.01, room.z + room.depth / 2]}
      rotation={[-Math.PI / 2, 0, 0]}
      receiveShadow
    >
      <planeGeometry args={[room.width, room.depth]} />
      {/* пол чуть глаже стен — даёт лёгкий блик от IBL */}
      <meshStandardMaterial color={color} side={THREE.DoubleSide} roughness={0.6} metalness={0} />
    </mesh>
  );
}

// ─── Furniture ───────────────────────────────────────
function FurnitureItem({ item }: { item: any }) {
  const h = item.height || 0.7;
  return (
    <group>
      <mesh
        position={[item.x + item.width / 2, h / 2, item.z + item.depth / 2]}
        castShadow
        receiveShadow
      >
        <boxGeometry args={[item.width, h, item.depth]} />
        <meshStandardMaterial color={item.color || '#8B5CF6'} roughness={0.7} metalness={0} />
      </mesh>
      <Text
        position={[item.x + item.width / 2, h + 0.15, item.z + item.depth / 2]}
        fontSize={0.15}
        color="#4C1D95"
        anchorX="center"
        anchorY="middle"
        rotation={[-Math.PI / 4, 0, 0]}
      >
        {item.name}
      </Text>
    </group>
  );
}

// ─── Opening (дверь/окно — единая модель) ─────────────
// Проём с backend = полигон (band ∩ вырез, ровно кусок стены) + type + sill_h
// + head_h. Рисуем по ВЫСОТНЫМ ЗОНАМ из этого же полигона:
//   стена [0..sill_h]      — подоконник (только окно, где sill>0);
//   стекло/проход [sill..head] — стекло (окно) или пусто (дверь — проход);
//   стена [head..потолок]  — перемычка (и дверь, и окно).
// Полигон совпадает с гранью соседней стены по построению → стык идеальный.
// Потолок — живой параметр (приходит с backend), не запечён.

// один кусок стены проёма между высотами y0..y1 (экструд полигона)
function buildOpeningGeometry(opening: any, h: number) {
  if (!opening.polygon || opening.polygon.length < 3) return null;
  const shape = new THREE.Shape();
  opening.polygon.forEach((p: number[], i: number) => {
    const x = p[0];
    const z = -p[1];
    if (i === 0) shape.moveTo(x, z);
    else shape.lineTo(x, z);
  });
  if (Array.isArray(opening.holes)) {
    for (const hole of opening.holes) {
      if (!hole || hole.length < 3) continue;
      const path = new THREE.Path();
      hole.forEach((p: number[], i: number) => {
        const x = p[0];
        const z = -p[1];
        if (i === 0) path.moveTo(x, z);
        else path.lineTo(x, z);
      });
      shape.holes.push(path);
    }
  }
  return new THREE.ExtrudeGeometry(shape, { depth: Math.max(h, 0.01), bevelEnabled: false });
}

function OpeningPart({ opening, y0, y1, glass }: any) {
  const geometry = useMemo(() => buildOpeningGeometry(opening, y1 - y0), [opening, y0, y1]);
  if (!geometry) return null;
  return (
    <mesh
      geometry={geometry}
      rotation={[-Math.PI / 2, 0, 0]}
      position={[0, y0, 0]}
      castShadow={!glass}
      receiveShadow={!glass}
    >
      {glass ? (
        <meshStandardMaterial
          color="#BAE6FD"
          transparent
          opacity={0.35}
          side={THREE.DoubleSide}
          roughness={0.08}
          metalness={0}
        />
      ) : (
        // тот же материал, что у стены — подоконник/перемычка часть стены
        <meshStandardMaterial color="#D1D5DB" roughness={0.92} metalness={0} />
      )}
    </mesh>
  );
}

function Opening({ opening, ceiling }: any) {
  const sill = opening.sill_h ?? 0;
  const head = opening.head_h ?? 2.1;
  const isWindow = opening.type === "window";
  return (
    <group>
      {/* подоконник снизу — только у окна */}
      {sill > 0.001 && <OpeningPart opening={opening} y0={0} y1={sill} />}
      {/* стекло — у окна, между подоконником и верхом (пока скрыто флагом) */}
      {isWindow && SHOW_WINDOW_GLASS && <OpeningPart opening={opening} y0={sill} y1={head} glass />}
      {/* перемычка сверху — у двери и окна */}
      <OpeningPart opening={opening} y0={head} y1={ceiling} />
    </group>
  );
}

// ─── Scene ───────────────────────────────────────────
interface SceneData {
  rooms: any[];
  walls: any[];
  render_walls?: any[];
  openings?: any[];
  door_height?: number;
  wall_height?: number;
  furniture: any[];
  doors: any[];
  windows: any[];
}

function Scene({ data }: { data: SceneData }) {

  const wallsToRender =
    data.render_walls && data.render_walls.length > 0
      ? data.render_walls
      : data.walls;

  const allX = [
  ...wallsToRender.flatMap(w =>
    w.polygon ? w.polygon.map((p: number[]) => p[0]) : [w.x1, w.x2]
  ),
  ...data.doors.map(d => d.x),
  ...data.windows.map(w => w.x),
  ...(SHOW_FURNITURE ? data.furniture.map(f => f.x) : [])
];

// Стены экструдируются из Shape(x, -y) и поворачиваются на -90° вокруг X, то есть
// стоят в мире на z = +y. Раньше здесь стояло -p[1]: камера и свет целились в
// зеркальную точку и план оказывался сбоку от центра вращения.
const allZ = [
  ...wallsToRender.flatMap(w =>
    w.polygon ? w.polygon.map((p: number[]) => p[1]) : [w.z1, w.z2]
  ),
  ...data.doors.map(d => d.z),
  ...data.windows.map(w => w.z),
  ...(SHOW_FURNITURE ? data.furniture.map(f => f.z) : [])
];

  const centerX =
    allX.length > 0 ? (Math.min(...allX) + Math.max(...allX)) / 2 : 0;

  const centerZ =
    allZ.length > 0 ? (Math.min(...allZ) + Math.max(...allZ)) / 2 : 0;

  const sceneSize = Math.max(
    allX.length > 0 ? Math.max(...allX) - Math.min(...allX) : 10,
    allZ.length > 0 ? Math.max(...allZ) - Math.min(...allZ) : 10,
    5
  );

  // Цель направленного света. Без неё он светит в мировой ноль, а квартира
  // стоит не в нуле — тогда камера теней промахивается мимо сцены и теней нет.
  const sunTarget = useMemo(() => {
    const o = new THREE.Object3D();
    o.position.set(centerX, 0, centerZ);
    return o;
  }, [centerX, centerZ]);

  return (
    <>
      <PerspectiveCamera
        makeDefault
        position={[centerX + sceneSize, sceneSize, centerZ + sceneSize]}
        fov={50}
      />

      <OrbitControls
        target={[centerX, 0, centerZ]}
        maxPolarAngle={Math.PI / 2.1}
        minDistance={2}
        maxDistance={sceneSize * 3}
      />

      {/* IBL-окружение: мягкая заливка и отражения — аналог irradiance volumes
          в Eevee. Собрано процедурно из Lightformer'ов, БЕЗ внешнего CDN
          (пресеты drei тянут HDRI со стороннего хоста — для продакшена плохо).
          background не включаем: нужен только свет, фон оставляем свой. */}
      {/* ВАЖНО про яркость: материалы тут светлые (стены #D1D5DB ≈ 0.82,
          пол ≈ 0.97). Суммарная освещённость должна оставаться около 1.0,
          иначе всё клипует в белое. Первая версия с intensity 1.2/0.85 и
          солнцем 2.0 давала полностью белый кадр — проверено замером. */}
      <Environment resolution={256}>
        {/* потолочная заливка — основной рассеянный свет */}
        <Lightformer
          intensity={0.55}
          form="rect"
          position={[0, 8, 0]}
          rotation={[Math.PI / 2, 0, 0]}
          scale={[20, 20, 1]}
          color="#ffffff"
        />
        {/* холодный «уличный» свет с двух сторон — даёт объём стенам */}
        <Lightformer
          intensity={0.35}
          form="rect"
          position={[-10, 3, 0]}
          rotation={[0, Math.PI / 2, 0]}
          scale={[12, 6, 1]}
          color="#dbeafe"
        />
        <Lightformer
          intensity={0.25}
          form="rect"
          position={[10, 3, 0]}
          rotation={[0, -Math.PI / 2, 0]}
          scale={[12, 6, 1]}
          color="#dbeafe"
        />
        {/* тёплый отскок снизу — убирает мертвенную синеву в тенях */}
        <Lightformer
          intensity={0.15}
          form="rect"
          position={[0, -3, 0]}
          rotation={[-Math.PI / 2, 0, 0]}
          scale={[20, 20, 1]}
          color="#fde68a"
        />
      </Environment>

      {/* ambient оставлен минимальным: заливку теперь даёт IBL, прежние 0.6
          «выжигали» сцену и убивали объём */}
      <ambientLight intensity={0.05} />

      {/* Солнце: единственный источник теней. Камера теней привязана к габариту
          сцены, иначе тени либо не попадают в кадр, либо мылятся. */}
      <primitive object={sunTarget} />
      <directionalLight
        position={[centerX + sceneSize * 0.7, sceneSize * 1.5, centerZ + sceneSize * 0.5]}
        target={sunTarget}
        intensity={1.2}
        castShadow
        shadow-mapSize={[2048, 2048]}
        shadow-radius={3}
        shadow-bias={-0.0005}
        shadow-normalBias={0.02}
        shadow-camera-near={0.5}
        shadow-camera-far={sceneSize * 5}
        shadow-camera-left={-sceneSize}
        shadow-camera-right={sceneSize}
        shadow-camera-top={sceneSize}
        shadow-camera-bottom={-sceneSize}
      />
      {/* подсветка теневой стороны, без теней — чтобы не удваивать стоимость */}
      <directionalLight
        position={[centerX - sceneSize * 0.6, sceneSize, centerZ - sceneSize * 0.6]}
        intensity={0.18}
      />

      <mesh
        rotation={[-Math.PI / 2, 0, 0]}
        position={[centerX, -0.01, centerZ]}
        receiveShadow
      >
        <planeGeometry args={[sceneSize * 3, sceneSize * 3]} />
        <meshStandardMaterial color="#F9FAFB" roughness={1} metalness={0} />
      </mesh>

      {data.rooms.map((room: any) => (
        <RoomFloor key={room.id} room={room} />
      ))}

      {wallsToRender.map((wall: any) => (
        <Wall key={wall.id} wall={wall} />
      ))}

      {(data.openings || []).map((op: any, i: number) => (
        <Opening key={`op_${i}`} opening={op} ceiling={data.wall_height || 2.8} />
      ))}

      {SHOW_FURNITURE && data.furniture.map((item: any) => (
        <FurnitureItem key={item.id} item={item} />
      ))}
    </>
  );
}

// ─── Export ──────────────────────────────────────────
export default function Scene3D({ data }: { data: SceneData }) {
  return (
    <div style={{ width: "100%", height: "100%" }}>
      {/* shadows → PCFShadowMap; мягкость даёт shadow-radius у солнца
          (PCFSoftShadowMap в three 0.183 устарел и молча откатывается).
          dpr [1,2] — резкость на retina с потолком по стоимости.
          Тон-маппинг ACES у R3F включён по умолчанию (flat=false), здесь только
          чуть поднимаем экспозицию под новое освещение. */}
      <Canvas
        shadows
        dpr={[1, 2]}
        gl={{ antialias: true, toneMappingExposure: 0.9 }}
      >
        <Scene data={data} />
      </Canvas>
    </div>
  );
}