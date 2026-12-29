import React, { useEffect, useRef, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { BACKEND_URL } from '../lib/config';
import { css, HEADING_FONTS } from '../lib/theme';
import type { LiveShirtProps, ShirtLook } from './LiveShirt';

type Draw = (canvas: HTMLCanvasElement, look: ShirtLook, what: { number: number; name: string; font: string }) => Promise<void>;

const BLACK: ShirtLook = { body: '#17191d', collar: '#17191d', cuffs: '#17191d', text: '#ffffff' };
const PAUSE = 60; // Milliseconds after a letter

let drawing: Promise<Draw> | undefined;

/** The admin panel draws in the same way. What is typed stays in the browser. */
function getDrawing(): Promise<Draw> {
  return drawing ??= new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = `${BACKEND_URL}/admin/static/shirt.js`;
    script.onload = () => resolve((window as unknown as { drawShirt: Draw }).drawShirt);
    script.onerror = reject;
    document.head.append(script);
  });
}

export function LiveShirt({ look, name, standIn, label, style }: LiveShirtProps) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [isDrawn, setIsDrawn] = useState(false);
  const [firstName] = useState(name);
  const isStandInRight = !look && name === firstName && !isDrawn;

  useEffect(() => {
    if (isStandInRight) return;
    const timer = setTimeout(async () => {
      try {
        const draw = await getDrawing();
        if (!canvas.current) return;
        await draw(canvas.current, look ?? BLACK, { number: 12, name, font: HEADING_FONTS });
        setIsDrawn(true);
      } catch {
        // The browser is too old, or has lost its connection. Then the first shirt stays.
      }
    }, PAUSE);
    return () => clearTimeout(timer);
  }, [isStandInRight, look, name]);

  return (
    <View role="img" aria-label={label} style={[styles.shirt, css('shirt'), style]}>
      <img className="shadow" src="/shirts/shadow.webp" alt="" />
      {!isDrawn && <img src={`/shirts/${standIn}.webp`} alt="" fetchPriority="high" />}
      <canvas ref={canvas} hidden={!isDrawn} />
    </View>
  );
}

const styles = StyleSheet.create({ shirt: { aspectRatio: 900 / 946 } });
