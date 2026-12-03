import '@testing-library/jest-dom';
import { TextDecoder, TextEncoder } from 'util';

// jsdom does not provide these; react-router needs them.
Object.assign(global, { TextEncoder, TextDecoder });
