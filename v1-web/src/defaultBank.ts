import type { QuestionBank } from './types';

export const DEFAULT_BANK_ID = 'bank-mexico-cultura-general';

export function createDefaultBank(): QuestionBank {
  return {
    id: DEFAULT_BANK_ID,
    name: 'Cultura General y México',
    updatedAt: Date.now(),
    questions: [
      {
        id: 'q-default-1',
        text: '¿En qué estado de México se encuentra la zona arqueológica de Chichén Itzá?',
        options: ['Quintana Roo', 'Yucatán', 'Campeche'],
        correctIndex: 1,
        optionCount: 3,
      },
      {
        id: 'q-default-2',
        text: '¿En qué año inició el movimiento de Independencia de México?',
        options: ['1810', '1821', '1910'],
        correctIndex: 0,
        optionCount: 3,
      },
      {
        id: 'q-default-3',
        text: '¿Cuál es la capital del estado de Nuevo León?',
        options: ['Saltillo', 'Guadalajara', 'Monterrey'],
        correctIndex: 2,
        optionCount: 3,
      },
      {
        id: 'q-default-4',
        text: '¿El ajolote mexicano es un anfibio endémico de los canales de Xochimilco?',
        options: ['Sí', 'No'],
        correctIndex: 0,
        optionCount: 2,
      },
      {
        id: 'q-default-5',
        text: '¿Cuál es el planeta más grande del sistema solar?',
        options: ['Saturno', 'Júpiter', 'Neptuno'],
        correctIndex: 1,
        optionCount: 3,
      },
      {
        id: 'q-default-6',
        text: '¿En qué alcaldía de la Ciudad de México se ubica la Casa Azul de Frida Kahlo?',
        options: ['Coyoacán', 'Tlalpan', 'Xochimilco'],
        correctIndex: 0,
        optionCount: 3,
      },
      {
        id: 'q-default-7',
        text: '¿Qué escritora novohispana es conocida como "La Décima Musa"?',
        options: ['Rosario Castellanos', 'Elena Poniatowska', 'Sor Juana Inés de la Cruz'],
        correctIndex: 2,
        optionCount: 3,
      },
      {
        id: 'q-default-8',
        text: '¿México tiene costa únicamente en el océano Pacífico?',
        options: ['Sí', 'No'],
        correctIndex: 1,
        optionCount: 2,
      },
      {
        id: 'q-default-9',
        text: '¿Cuál es el símbolo químico del oro en la tabla periódica?',
        options: ['Ag', 'Au', 'Or'],
        correctIndex: 1,
        optionCount: 3,
      },
      {
        id: 'q-default-10',
        text: '¿Cómo se llama la pirámide más alta de Teotihuacán?',
        options: ['Pirámide del Sol', 'Pirámide de la Luna', 'Templo de Kukulkán'],
        correctIndex: 0,
        optionCount: 3,
      },
    ],
  };
}
