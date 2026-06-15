import { Tree, formatFiles } from '@nx/devkit';
import { libraryGenerator } from '@nx/angular/generators';
import { IvapFeatureGeneratorSchema } from './schema';

export async function ivapFeatureGenerator(tree: Tree, options: IvapFeatureGeneratorSchema) {
  // Wrap the @nx/angular:library generator to enforce Zoneless/Signals architecture
  await libraryGenerator(tree, {
    name: options.name,
    directory: `libs/${options.name}`,
    standalone: true,
    routing: true,
    style: 'scss',
    prefix: 'app',
    changeDetection: 'OnPush',
    linter: 'eslint',
    unitTestRunner: 'jest',
    tags: `scope:${options.name},type:feature`,
  });

  // We can add further custom file generation here if we want to provide base feature structures
  // (e.g. state management, API service scaffolds)

  await formatFiles(tree);
}

export default ivapFeatureGenerator;
